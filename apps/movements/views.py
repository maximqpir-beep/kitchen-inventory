"""Формы фильтрации, создание, редактирование и POST-действия."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.db.models import Q
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from config import orm
from config.view_mixins import DataMixin
from .forms import MovementFilterForm, MovementForm
from .models import Movement
from .permissions import can_manage_movements, visible_movements
from .services import cancel_movement, complete_movement, save_plan


class MovementPageMixin(LoginRequiredMixin, DataMixin):
    model = Movement
    active = "moves"
    pk_url_kwarg = "movement_id"

    def get_queryset(self):
        return visible_movements(self.request.user, orm.movement_list())


class MovementListView(MovementPageMixin, ListView):
    template_name = "movements/movement_list.html"
    context_object_name = "movements"
    page_title = "Перемещения"
    ordering = ("-scheduled_for", "-pk")
    allow_empty = True
    sort_fields = {
        "newest": ordering,
        "oldest": ("scheduled_for", "pk"),
        "item": ("item__name_search", "pk"),
    }

    def get_queryset(self):
        params = self.request.GET.copy()
        aliases = {
            "-1": "all", "0": "COMPLETED", "1": "CANCELLED", "2": "PLANNED"
        }
        if params.get("status") in aliases:
            params["status"] = aliases[params["status"]]
        self.filter_form = MovementFilterForm(params)
        entries = super().get_queryset()
        if not self.filter_form.is_valid():
            return entries.none()
        data = self.filter_form.cleaned_data
        if data["date"]:
            entries = entries.for_date(data["date"])
        status_filters = {
            "PLANNED": entries.active,
            "COMPLETED": entries.completed,
            "CANCELLED": entries.cancelled,
        }
        if data["status"] in status_filters:
            entries = status_filters[data["status"]]()
        if data["room"]:
            entries = entries.filter(
                Q(source=data["room"]) | Q(target=data["room"])
            )
        if data["item"]:
            entries = entries.filter(item=data["item"])
        if data["q"]:
            query = data["q"].casefold()
            entries = entries.filter(
                Q(item__name_search__contains=query)
                | Q(target__name_search__contains=query)
            )
        return entries.order_by(
            *self.sort_fields.get(data["sort"], self.ordering)
        )

    def paginate_queryset(self, queryset, page_size):
        if not self.filter_form.is_valid():
            paginator = self.get_paginator(queryset, page_size)
            page = paginator.page(1)
            return paginator, page, page.object_list, False
        return super().paginate_queryset(queryset, page_size)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            entries=[
                {"movement": move, "created_at": move.created_at}
                for move in context["page_obj"]
            ],
            form=self.filter_form,
        )
        return context

    def render_to_response(self, context, **response_kwargs):
        response_kwargs.setdefault(
            "status", 200 if self.filter_form.is_valid() else 400
        )
        return super().render_to_response(context, **response_kwargs)


class MovementDetailView(MovementPageMixin, DetailView):
    template_name = "movements/movement_detail.html"
    context_object_name = "movement"
    page_title = "Карточка перемещения"

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            created_at=self.object.created_at, **kwargs
        )


def add_errors(form, error):
    if hasattr(error, "error_dict"):
        for field, errors in error.error_dict.items():
            form.add_error(field if field in form.fields else None, errors)
    else:
        form.add_error(None, error)


class MovementFormMixin(MovementPageMixin):
    form_class = MovementForm
    template_name = "movements/movement_form.html"
    http_method_names = ["get", "post", "head", "options"]
    context_object_name = "movement"

    def form_valid(self, form):
        try:
            self.object = save_plan(form.save(commit=False))
        except ValidationError as error:
            add_errors(form, error)
            return self.form_invalid(form)
        except IntegrityError:
            form.add_error(
                None, "План для этой партии на выбранную дату уже существует."
            )
            return self.form_invalid(form)
        messages.success(self.request, "План перемещения сохранен.")
        return HttpResponseRedirect(self.get_success_url())


class MovementCreateView(MovementFormMixin, CreateView):
    page_title = "Новое перемещение"

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)


class NonPlannedMovement(Exception):
    pass


class MovementUpdateView(MovementFormMixin, UpdateView):
    page_title = "Редактирование перемещения"

    def get_object(self, queryset=None):
        movement = super().get_object(queryset)
        if movement.status != Movement.Status.PLANNED:
            raise NonPlannedMovement
        return movement

    def dispatch(self, request, *args, **kwargs):
        try:
            return super().dispatch(request, *args, **kwargs)
        except NonPlannedMovement:
            return render(
                request,
                "400.html",
                {
                    "error": (
                        "Редактировать можно только запланированную запись."
                    ),
                },
                status=400,
            )


def change_status(request, movement_id, operation):
    get_object_or_404(visible_movements(request.user), pk=movement_id)
    try:
        operation(movement_id)
    except ValidationError as error:
        messages.error(request, "; ".join(error.messages))
    else:
        messages.success(request, "Статус перемещения изменен.")
    return redirect("movements:detail", movement_id=movement_id)


@login_required
@require_POST
def cancel(request, movement_id):
    return change_status(request, movement_id, cancel_movement)


@login_required
@require_POST
def complete(request, movement_id):
    if not can_manage_movements(request.user):
        get_object_or_404(visible_movements(request.user), pk=movement_id)
        raise PermissionDenied
    return change_status(request, movement_id, complete_movement)

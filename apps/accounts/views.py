"""Страницы регистрации, профиля и персональных настроек."""

from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import render
from django.urls import reverse_lazy
from django.views.generic import CreateView, TemplateView, UpdateView

from .forms import ProfileForm, SignupForm


class SignupView(CreateView):
    form_class = SignupForm
    template_name = "accounts/form.html"
    extra_context = {
        "heading": "Регистрация",
        "submit_label": "Создать аккаунт",
    }
    success_url = reverse_lazy("accounts:signup_done")


class ProfileView(LoginRequiredMixin, TemplateView):
    template_name = "accounts/profile.html"


class ProfileUpdateView(LoginRequiredMixin, UpdateView):
    form_class = ProfileForm
    template_name = "accounts/form.html"
    extra_context = {
        "heading": "Редактирование профиля",
        "submit_label": "Сохранить",
    }
    success_url = reverse_lazy("accounts:profile")

    def get_object(self, queryset=None):
        return self.request.user


def csrf_failure(request, reason=""):
    return render(request, "accounts/csrf_error.html", status=403)

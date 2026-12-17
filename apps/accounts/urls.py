"""Штатные маршруты Django для работы с учётной записью."""

from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy
from django.views.generic import TemplateView

from .forms import LocalPasswordResetForm, LoginForm
from .views import ProfileUpdateView, ProfileView, SignupView

app_name = "accounts"


def account_form(view_class, heading, submit_label, **kwargs):
    return view_class.as_view(
        template_name="accounts/form.html",
        extra_context={"heading": heading, "submit_label": submit_label},
        **kwargs,
    )


def confirmation(heading, message):
    return TemplateView.as_view(
        template_name="accounts/confirmation.html",
        extra_context={"heading": heading, "message": message},
    )


urlpatterns = [
    path(
        "login/",
        auth_views.LoginView.as_view(
            template_name="accounts/login.html", authentication_form=LoginForm
        ),
        name="login",
    ),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("signup/", SignupView.as_view(), name="signup"),
    path(
        "signup/done/",
        confirmation("Аккаунт создан", "Теперь можно войти в приложение."),
        name="signup_done",
    ),
    path("profile/", ProfileView.as_view(), name="profile"),
    path("profile/edit/", ProfileUpdateView.as_view(), name="profile_edit"),
    path(
        "password/change/",
        account_form(
            auth_views.PasswordChangeView,
            "Смена пароля",
            "Изменить пароль",
            success_url=reverse_lazy("accounts:password_change_done"),
        ),
        name="password_change",
    ),
    path(
        "password/change/done/",
        confirmation("Пароль изменён", "Вы можете продолжить работу."),
        name="password_change_done",
    ),
    path(
        "password/reset/",
        account_form(
            auth_views.PasswordResetView,
            "Восстановление пароля",
            "Отправить ссылку",
            form_class=LocalPasswordResetForm,
            email_template_name="accounts/reset_email.txt",
            subject_template_name="accounts/reset_subject.txt",
            success_url=reverse_lazy("accounts:password_reset_done"),
        ),
        name="password_reset",
    ),
    path(
        "password/reset/done/",
        confirmation(
            "Запрос получен",
            "Если к адресу привязан аккаунт, для него сформирована ссылка.",
        ),
        name="password_reset_done",
    ),
    path(
        "password/reset/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="accounts/reset_confirm.html",
            success_url=reverse_lazy("accounts:password_reset_complete"),
        ),
        name="password_reset_confirm",
    ),
    path(
        "password/reset/complete/",
        confirmation("Пароль восстановлен", "Войдите с новым паролем."),
        name="password_reset_complete",
    ),
]

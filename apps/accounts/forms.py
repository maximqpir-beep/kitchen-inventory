"""Формы Django для входа, регистрации и редактирования профиля."""

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import (
    AuthenticationForm,
    PasswordResetForm,
    UserCreationForm,
)


class LoginForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Имя пользователя"


class UniqueEmailMixin:
    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        users = get_user_model()._default_manager.filter(email__iexact=email)
        if self.instance.pk:
            users = users.exclude(pk=self.instance.pk)
        if users.exists():
            raise forms.ValidationError("Этот адрес уже используется.")
        return email


class SignupForm(UniqueEmailMixin, UserCreationForm):
    email = forms.EmailField(label="Электронная почта")

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ("username", "email")

    def clean_username(self):
        username = super().clean_username()
        if username.casefold() in {"admin", "administrator", "root"}:
            raise forms.ValidationError("Выберите другое имя пользователя.")
        return username


class ProfileForm(UniqueEmailMixin, forms.ModelForm):
    email = forms.EmailField(label="Электронная почта")

    class Meta:
        model = get_user_model()
        fields = ("first_name", "last_name", "email")


class LocalPasswordResetForm(PasswordResetForm):
    def get_users(self, email):
        # Старые записи могут иметь одинаковый адрес. Не рассылать таким
        # записям ссылки на другие аккаунты: сначала уточнить адреса.
        if get_user_model()._default_manager.filter(
            email__iexact=email, is_active=True
        ).count() == 1:
            yield from super().get_users(email)

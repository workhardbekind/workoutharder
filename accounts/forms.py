from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError


class RegisterForm(forms.Form):
    """Email + password registration. Email is used as the User.username."""

    first_name = forms.CharField(max_length=50, label="First name")
    last_name = forms.CharField(max_length=50, required=False, label="Last name")
    email = forms.EmailField(max_length=150)
    password1 = forms.CharField(widget=forms.PasswordInput, label="Password", min_length=8)
    password2 = forms.CharField(widget=forms.PasswordInput, label="Confirm password")

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()
        if not email:
            raise ValidationError("Email is required.")
        if User.objects.filter(username__iexact=email).exists() or User.objects.filter(email__iexact=email).exists():
            raise ValidationError("An account with this email already exists. Try signing in instead.")
        return email

    def clean_password1(self):
        password = self.cleaned_data.get("password1") or ""
        # Build a temporary user so the validators can compare to email/name
        temp_user = User(
            username=(self.data.get("email") or "").strip().lower(),
            first_name=self.data.get("first_name", ""),
            last_name=self.data.get("last_name", ""),
        )
        try:
            validate_password(password, user=temp_user)
        except ValidationError as e:
            raise ValidationError(list(e.messages))
        return password

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get("password1")
        p2 = cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Passwords don't match.")
        return cleaned

    def save(self):
        from .models import UserProfile
        user = User.objects.create_user(
            username=self.cleaned_data["email"],
            email=self.cleaned_data["email"],
            password=self.cleaned_data["password1"],
            first_name=self.cleaned_data["first_name"],
            last_name=self.cleaned_data.get("last_name") or "",
        )
        UserProfile.objects.get_or_create(user=user)
        return user


class PasswordLoginForm(forms.Form):
    email = forms.CharField(label="Email")  # CharField so they can also paste a username for legacy
    password = forms.CharField(widget=forms.PasswordInput)

    def clean(self):
        cleaned = super().clean()
        email = (cleaned.get("email") or "").strip().lower()
        password = cleaned.get("password")
        if not email or not password:
            return cleaned

        user = authenticate(username=email, password=password)
        # Fallback: try matching by `email` field if the username lookup didn't hit
        if user is None:
            try:
                candidate = User.objects.get(email__iexact=email)
                user = authenticate(username=candidate.username, password=password)
            except (User.DoesNotExist, User.MultipleObjectsReturned):
                user = None
        if user is None:
            raise ValidationError("Wrong email or password.")
        if not user.is_active:
            raise ValidationError("This account is disabled.")
        cleaned["user"] = user
        return cleaned

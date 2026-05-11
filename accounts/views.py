import secrets
from datetime import datetime, timezone as dt_timezone

import requests
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import redirect, render

from .models import UserProfile


def login_view(request):
    if request.user.is_authenticated:
        return redirect("/")
    return render(request, "accounts/login.html")


def pocketid_login(request):
    state = secrets.token_urlsafe(32)
    request.session["oidc_state"] = state

    provider = settings.POCKETID_PROVIDER_URL.rstrip("/")
    try:
        discovery = requests.get(
            f"{provider}/.well-known/openid-configuration", timeout=10
        ).json()
        authorize_endpoint = discovery.get("authorization_endpoint", f"{provider}/authorize")
    except Exception:
        authorize_endpoint = f"{provider}/authorize"

    params = {
        "response_type": "code",
        "client_id": settings.POCKETID_CLIENT_ID,
        "redirect_uri": f"https://{settings.MAIN_HOST}/accounts/pocketid/callback/",
        "scope": "openid profile email",
        "state": state,
    }
    from urllib.parse import urlencode
    return redirect(f"{authorize_endpoint}?{urlencode(params)}")


def pocketid_callback(request):
    code = request.GET.get("code")
    state = request.GET.get("state")

    if not code or state != request.session.pop("oidc_state", None):
        messages.error(request, "Authentication failed. Please try again.")
        return redirect("accounts:login")

    provider = settings.POCKETID_PROVIDER_URL.rstrip("/")
    try:
        discovery = requests.get(
            f"{provider}/.well-known/openid-configuration", timeout=10
        ).json()
        token_endpoint = discovery.get("token_endpoint", f"{provider}/api/oidc/token")
        userinfo_endpoint = discovery.get("userinfo_endpoint", f"{provider}/api/oidc/userinfo")
    except Exception:
        token_endpoint = f"{provider}/api/oidc/token"
        userinfo_endpoint = f"{provider}/api/oidc/userinfo"

    try:
        token_resp = requests.post(token_endpoint, data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": f"https://{settings.MAIN_HOST}/accounts/pocketid/callback/",
            "client_id": settings.POCKETID_CLIENT_ID,
            "client_secret": settings.POCKETID_CLIENT_SECRET,
        }, timeout=15)
        token_data = token_resp.json()
        if "access_token" not in token_data:
            messages.error(request, f"PocketID token exchange failed: {token_data.get('error_description', token_data.get('error', 'unknown error'))}")
            return redirect("accounts:login")

        userinfo_resp = requests.get(userinfo_endpoint, headers={
            "Authorization": f"Bearer {token_data['access_token']}"
        }, timeout=15)
        userinfo = userinfo_resp.json()
    except Exception as e:
        messages.error(request, f"Could not connect to PocketID: {e}")
        return redirect("accounts:login")

    sub = userinfo.get("sub", "")
    email = userinfo.get("email", "")
    name = userinfo.get("name", "")
    picture = userinfo.get("picture", "")

    profile = UserProfile.objects.filter(pocketid_sub=sub).first()
    if profile:
        user = profile.user
        if email and user.email != email:
            user.email = email
            user.save(update_fields=["email"])
        if picture and profile.avatar_url != picture:
            profile.avatar_url = picture
            profile.save(update_fields=["avatar_url"])
    else:
        user = User.objects.filter(email=email).first() if email else None
        if not user:
            username = email.split("@")[0] if email else f"user_{sub[:8]}"
            base = username
            counter = 1
            while User.objects.filter(username=username).exists():
                username = f"{base}{counter}"
                counter += 1
            first_name = name.split()[0] if name else ""
            last_name = " ".join(name.split()[1:]) if name else ""
            user = User.objects.create_user(
                username=username, email=email,
                first_name=first_name, last_name=last_name,
            )
        profile, _ = UserProfile.objects.get_or_create(user=user)
        profile.pocketid_sub = sub
        profile.display_name = profile.display_name or name
        profile.avatar_url = profile.avatar_url or picture
        profile.save()

    if user.email == "dave@stayflymedia.com" and not user.is_superuser:
        user.is_staff = True
        user.is_superuser = True
        user.save(update_fields=["is_staff", "is_superuser"])

    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    messages.success(request, f"Welcome back, {profile.name}!")

    pending_invite = request.session.pop("pending_family_invite", None)
    if pending_invite:
        from families.models import Family, FamilyMembership
        try:
            family = Family.objects.get(invite_code=pending_invite)
            if not FamilyMembership.objects.filter(family=family, user=user).exists():
                FamilyMembership.objects.create(family=family, user=user)
                messages.success(request, f"You joined '{family.name}'!")
            return redirect("families:detail", pk=family.pk)
        except Family.DoesNotExist:
            pass

    return redirect("/")


def strava_connect(request):
    if not request.user.is_authenticated:
        return redirect("accounts:login")

    state = secrets.token_urlsafe(32)
    request.session["strava_state"] = state

    params = {
        "client_id": settings.STRAVA_CLIENT_ID,
        "redirect_uri": settings.STRAVA_REDIRECT_URI,
        "response_type": "code",
        "scope": "read,activity:read_all",
        "state": state,
        "approval_prompt": "auto",
    }
    from urllib.parse import urlencode
    return redirect(f"https://www.strava.com/oauth/authorize?{urlencode(params)}")


def strava_callback(request):
    code = request.GET.get("code")
    state = request.GET.get("state")

    if not code or state != request.session.pop("strava_state", None):
        messages.error(request, "Strava connection failed.")
        return redirect("accounts:profile")

    try:
        resp = requests.post("https://www.strava.com/oauth/token", data={
            "client_id": settings.STRAVA_CLIENT_ID,
            "client_secret": settings.STRAVA_CLIENT_SECRET,
            "code": code,
            "grant_type": "authorization_code",
        }, timeout=15)
        data = resp.json()
    except Exception:
        messages.error(request, "Could not connect to Strava.")
        return redirect("accounts:profile")

    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    profile.strava_id = data["athlete"]["id"]
    profile.strava_access_token = data["access_token"]
    profile.strava_refresh_token = data["refresh_token"]
    profile.strava_token_expires_at = datetime.fromtimestamp(
        data["expires_at"], tz=dt_timezone.utc
    )
    profile.strava_connected = True
    if not profile.avatar_url and data["athlete"].get("profile"):
        profile.avatar_url = data["athlete"]["profile"]
    if not profile.display_name:
        athlete = data["athlete"]
        profile.display_name = f"{athlete.get('firstname', '')} {athlete.get('lastname', '')}".strip()
    profile.save()

    messages.success(request, "Strava connected! Your activities will sync shortly.")
    from activities.sync import sync_recent_activities
    sync_recent_activities(request.user)

    return redirect("accounts:profile")


@login_required
def strava_disconnect(request):
    if request.method == "POST":
        profile = request.user.profile
        profile.strava_connected = False
        profile.strava_access_token = ""
        profile.strava_refresh_token = ""
        profile.strava_id = None
        profile.save()
        messages.success(request, "Strava disconnected.")
    return redirect("accounts:profile")


@login_required
def profile_view(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    return render(request, "accounts/profile.html", {"profile": profile})


@login_required
def profile_edit(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if request.method == "POST":
        profile.display_name = request.POST.get("display_name", "").strip()
        profile.bio = request.POST.get("bio", "").strip()
        unit_system = request.POST.get("unit_system", "metric")
        if unit_system in ("metric", "imperial"):
            profile.unit_system = unit_system
        profile.email_weekly_digest = request.POST.get("email_weekly_digest") == "on"
        profile.save(update_fields=["display_name", "bio", "unit_system", "email_weekly_digest"])
        messages.success(request, "Profile updated.")
        return redirect("accounts:profile")
    return render(request, "accounts/profile_edit.html", {"profile": profile})


def logout_view(request):
    logout(request)
    return redirect("/")

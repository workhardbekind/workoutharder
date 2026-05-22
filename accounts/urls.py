from django.urls import path
from . import views

app_name = "accounts"

urlpatterns = [
    path("login/", views.login_view, name="login"),
    path("register/", views.register_view, name="register"),
    path("logout/", views.logout_view, name="logout"),
    path("pocketid/login/", views.pocketid_login, name="pocketid_login"),
    path("pocketid/callback/", views.pocketid_callback, name="pocketid_callback"),
    path("strava/connect/", views.strava_connect, name="strava_connect"),
    path("strava/callback/", views.strava_callback, name="strava_callback"),
    path("strava/disconnect/", views.strava_disconnect, name="strava_disconnect"),
    path("profile/", views.profile_view, name="profile"),
    path("profile/edit/", views.profile_edit, name="profile_edit"),
    path("integrations/", views.integrations, name="integrations"),
    path("integrations/rotate-token/", views.rotate_api_token, name="rotate_api_token"),
    path("users/<str:username>/", views.user_profile_view, name="user_profile"),
]

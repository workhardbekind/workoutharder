from django.urls import path
from . import views

app_name = "families"

urlpatterns = [
    path("", views.family_list, name="list"),
    path("create/", views.family_create, name="create"),
    path("join/", views.family_join, name="join"),
    path("invite/<slug:code>/", views.family_invite_join, name="invite_join"),
    path("<int:pk>/", views.family_detail, name="detail"),
    path("<int:pk>/settings/", views.family_settings, name="settings"),
    path("<int:pk>/leave/", views.family_leave, name="leave"),
    path("<int:pk>/remove/<int:user_id>/", views.family_remove_member, name="remove_member"),
]

from django.urls import path
from . import views

app_name = "challenges"

urlpatterns = [
    path("", views.challenge_list, name="list"),
    path("create/", views.challenge_create, name="create"),
    path("join/", views.challenge_join, name="join"),
    path("<int:pk>/", views.challenge_detail, name="detail"),
    path("<int:pk>/join/", views.challenge_join_direct, name="join_direct"),
    path("<int:pk>/leave/", views.challenge_leave, name="leave"),
    path("<int:pk>/refresh/", views.challenge_refresh, name="refresh"),
]

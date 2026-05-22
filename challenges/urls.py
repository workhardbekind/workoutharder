from django.urls import path
from . import views

app_name = "challenges"

urlpatterns = [
    path("", views.challenge_list, name="list"),
    path("create/", views.challenge_create, name="create"),
    path("join/", views.challenge_join, name="join"),
    path("<int:pk>/", views.challenge_detail, name="detail"),
    path("<int:pk>/edit/", views.challenge_edit, name="edit"),
    path("<int:pk>/join/", views.challenge_join_direct, name="join_direct"),
    path("<int:pk>/leave/", views.challenge_leave, name="leave"),
    path("<int:pk>/refresh/", views.challenge_refresh, name="refresh"),
    path("<int:pk>/chat/", views.challenge_post_message, name="post_message"),
    path("<int:pk>/chat/poll/", views.challenge_chat_poll, name="chat_poll"),
]

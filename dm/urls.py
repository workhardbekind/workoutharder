from django.urls import path
from . import views

app_name = "dm"

urlpatterns = [
    path("", views.inbox, name="inbox"),
    path("unread-count/", views.unread_count_api, name="unread_count"),
    path("<str:username>/", views.conversation_view, name="conversation"),
    path("<str:username>/poll/", views.poll_messages, name="poll"),
]

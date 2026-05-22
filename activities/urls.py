from django.urls import path
from . import views
from . import api

app_name = "activities"

urlpatterns = [
    path("", views.activity_list, name="list"),
    path("sync/", views.sync_activities, name="sync"),
    path("webhook/strava/", views.strava_webhook, name="strava_webhook"),
]

api_urlpatterns = [
    path("api/v1/activities/", api.ingest_activity, name="api_ingest"),
    path("api/v1/whoami/", api.whoami, name="api_whoami"),
]

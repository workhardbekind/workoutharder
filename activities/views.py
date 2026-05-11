import hashlib
import hmac
import json

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from .models import Activity
from .sync import sync_recent_activities, sync_single_activity


@login_required
def activity_list(request):
    activities = Activity.objects.filter(user=request.user)[:50]
    return render(request, "activities/list.html", {"activities": activities})


@login_required
def sync_activities(request):
    if request.method == "POST":
        profile = request.user.profile
        if not profile.strava_connected:
            return JsonResponse({"error": "Strava not connected"}, status=400)
        count = sync_recent_activities(request.user, days=60)
        if request.htmx:
            activities = Activity.objects.filter(user=request.user)[:50]
            return render(request, "activities/_activity_list.html", {"activities": activities})
        return JsonResponse({"synced": count})
    return HttpResponse(status=405)


@csrf_exempt
def strava_webhook(request):
    if request.method == "GET":
        challenge = request.GET.get("hub.challenge")
        verify_token = request.GET.get("hub.verify_token")
        if verify_token == settings.SECRET_KEY[:16]:
            return JsonResponse({"hub.challenge": challenge})
        return HttpResponse(status=403)

    if request.method == "POST":
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            return HttpResponse(status=400)

        if data.get("object_type") == "activity" and data.get("aspect_type") == "create":
            owner_id = data.get("owner_id")
            activity_id = data.get("object_id")
            from accounts.models import UserProfile
            try:
                profile = UserProfile.objects.get(strava_id=owner_id, strava_connected=True)
                sync_single_activity(profile.user, activity_id)

                from challenges.models import ChallengeParticipant
                for cp in ChallengeParticipant.objects.filter(
                    user=profile.user, challenge__is_active=True
                ):
                    cp.challenge.recalculate_leaderboard()
            except UserProfile.DoesNotExist:
                pass

        return HttpResponse(status=200)

    return HttpResponse(status=405)

from django.db.models.signals import post_save
from django.dispatch import receiver


def _safe_check(user):
    if not user:
        return
    try:
        from .rules import check_and_award
        check_and_award(user)
    except Exception:
        # Trophies should never break a write
        pass


def register_signals():
    from challenges.models import ChallengeParticipant
    from families.models import FamilyMembership

    @receiver(post_save, sender=ChallengeParticipant, weak=False)
    def on_challenge_participant_saved(sender, instance, created, **kwargs):
        if created:
            _safe_check(instance.user)

    @receiver(post_save, sender=FamilyMembership, weak=False)
    def on_family_membership_saved(sender, instance, created, **kwargs):
        if created:
            _safe_check(instance.user)

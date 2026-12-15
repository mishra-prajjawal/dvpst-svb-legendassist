from core.state import database
import re
from django.dispatch import receiver
from django.db import transaction
from django.utils import timezone
from events.signals import donation_posted, donation_claimed, donation_collected, ngo_verified, user_banned
from events.sse import sse_manager

def parse_servings_from_quantity(quantity_str):
    """
    Helper to extract a numeric serving count from a quantity string.
    e.g. '30 servings' -> 30, '5 kg' -> 5, 'Rice' -> 10 (default).
    """
    match = re.search(r'\d+', quantity_str)
    if match:
        return int(match.group())
    return 10  # Fallback default score points

@receiver(donation_posted)
@receiver(donation_claimed)
@receiver(donation_collected)
def notify_dashboards(sender, donation, **kwargs):
    transaction.on_commit(lambda: sse_manager.notify(donation.donor_id), using=database.get())


@receiver(ngo_verified)
@receiver(user_banned)
def notify_account(sender, **kwargs):
    user = kwargs.get("ngo_user") or kwargs["target_user"]
    transaction.on_commit(lambda: sse_manager.notify(user.pk, feed=False), using=database.get())


@receiver(donation_collected)
def handle_donation_collected(sender, donation, ngo, **kwargs):
    donor = donation.donor
    servings = parse_servings_from_quantity(donation.quantity)
    points_to_add = max(10, servings)

    # Atomically award impact score points to the donor
    with transaction.atomic(using=database.get()):
        from accounts.models import User
        db_donor = User.objects.select_for_update().get(pk=donor.pk)
        db_donor.impact_score += points_to_add
        db_donor.save()


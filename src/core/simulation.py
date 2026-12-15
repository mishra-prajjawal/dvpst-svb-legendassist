from datetime import timedelta

from django.conf import settings
from django.contrib.auth import logout
from django.contrib.auth.hashers import make_password
from django.contrib.sessions.models import Session
from django.core.management import call_command
from django.http import Http404, HttpResponseForbidden
from django.utils.cache import patch_vary_headers
from threading import Lock
from core.state import database
from django.db import transaction
from django.shortcuts import redirect
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import User
from donations.models import Donation, QualityFeedback

_lock = Lock()
_ready = False


def initialize():
    global _ready
    with _lock:
        if not _ready:
            call_command(
                "migrate", database="simulation", interactive=False, verbosity=0
            )
            populate()
            _ready = True


def preview(get_response):
    def dispatch(request):
        mode = request.GET.get("demo") if request.method == "GET" else None
        if mode in ("true", "false"):
            query = request.GET.copy()
            query.pop("demo")
            # Always redirect within this origin, including behind a proxy.
            path = "/" + request.path.lstrip("/")
            response = redirect(path + ("?" + query.urlencode() if query else ""))
            response.set_cookie(
                "fc_demo",
                mode,
                secure=settings.SESSION_COOKIE_SECURE,
                httponly=True,
                samesite="Lax",
            )
            response["Cache-Control"] = "no-store"
            return response
        request.simulation = request.COOKIES.get("fc_demo") == "true"
        request.preview = not request.simulation
        if not request.simulation:
            response = get_response(request)
            patch_vary_headers(response, ["Cookie"])
            return response

        token = database.set("simulation")
        try:
            initialize()
            # Keep live sessions and CSRF tokens intact while switching modes.
            names = (settings.SESSION_COOKIE_NAME, settings.CSRF_COOKIE_NAME)
            for name in names:
                request.COOKIES.pop(name, None)
                if "demo_" + name in request.COOKIES:
                    request.COOKIES[name] = request.COOKIES["demo_" + name]
            if request.path in ("/signup/", "/auth/register/"):
                return redirect("login")
            if request.path.startswith(("/admin/", "/media/")):
                return HttpResponseForbidden()
            if request.path == "/login/":
                featured = ["admin", "donor1", "ngo1", "ngo2"]
                actors = User.objects.filter(
                    email__endswith="@demo.invalid", is_banned=False
                ).order_by("role", "id")
                request.actors = sorted(
                    actors,
                    key=lambda u: (
                        featured.index(u.username)
                        if u.username in featured
                        else len(featured)
                    ),
                )
            response = get_response(request)
            for name in names:
                if name in response.cookies:
                    cookie = response.cookies.pop(name)
                    response.cookies["demo_" + name] = cookie.value
                    response.cookies["demo_" + name].update(cookie)
            response["Cache-Control"] = "private, no-store"
            return response
        finally:
            database.reset(token)

    return dispatch


@require_POST
def reset(request):
    if not getattr(request, "simulation", False):
        raise Http404
    populate()
    logout(request)
    return redirect("login")


def populate():
    if database.get() != "simulation":
        raise RuntimeError("Expected a disposable simulation database")
    with transaction.atomic(using="simulation"):
        _seed()


def _seed():
    password = make_password("FoodDemo!2026")
    Session.objects.all().delete()
    Donation.objects.all().delete()
    User.objects.all().delete()
    donors, recipients = [], []
    for role, count in [("Admin", 2), ("Donor", 12), ("NGO", 8)]:
        for n in range(1, count + 1):
            name = "admin" if role == "Admin" and n == 1 else f"{role.lower()}{n}"
            account = User(
                username=name,
                email=f"{name}@demo.invalid",
                password=password,
                role=role,
                is_verified=n not in (2, 6, 8),
                address=f"{20+n} Orchard Lane, Meadow Park",
                contact_info=f"+1 202 555 01{n:02}",
            )
            if role == "NGO":
                recipients.append(account)
            elif role == "Donor":
                donors.append(account)
            account.save()
    now = timezone.now()
    month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    months = [month]
    for _ in range(5):
        months.append((months[-1] - timedelta(days=1)).replace(day=1))
    for i in range(40):
        donor = donors[i % 12]
        ngo = recipients[[0, 2, 3, 4, 6][i % 5]]
        servings = 12 + (i * 7) % 39
        collected = months[(i - 16) % 6] if i >= 16 else None
        expiry = (collected or now) + timedelta(hours=3 + i % 5)
        if i in (8, 9):
            expiry = now - timedelta(hours=2)
        elif i == 0:
            expiry = now + timedelta(minutes=45)
        meal = Donation.objects.create(
            donor=donor,
            address=donor.address,
            quantity=f"{servings} servings",
            food_item=[
                "Vegetable biryani",
                "Lentil soup",
                "Paneer wraps",
                "Herb pasta",
                "Chickpea curry",
                "Tomato rice",
                "Garden sandwiches",
            ][i % 7],
            expiry_time=expiry,
            collected_at=collected,
            claimed_by=ngo if i >= 10 else None,
            status="Collected" if collected else "Claimed" if i >= 10 else "Available",
        )
        Donation.objects.filter(pk=meal.pk).update(
            created_at=(collected or now) - timedelta(minutes=30 + i)
        )
        if collected:
            donor.impact_score += servings
            donor.save(update_fields=["impact_score"])
            if i % 4:
                QualityFeedback.objects.create(
                    donation=meal, ngo=ngo, acceptable=i % 7 != 0
                )

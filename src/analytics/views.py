from django.db.models import Sum
from django.db.models.functions import TruncMonth
import datetime
from collections import defaultdict
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from donations.models import Donation, DonationStatus, QualityFeedback

@login_required
def impact_report(request):
    """
    Computes and renders database-agnostic aggregates of platform servings,
    NGO quality checks, and monthly trends for Chart.js rendering.
    """
    # 1. Platform-wide stats
    collected_donations = Donation.objects.filter(status=DonationStatus.COLLECTED)
    total_listings_saved = collected_donations.count()

    total_servings = collected_donations.aggregate(total=Sum("servings", default=0))["total"]

    # Calculate kilograms (assume 0.3kg per serving equivalent)
    total_kgs = round(total_servings * 0.3, 1)

    # 2. Quality Approval Rate
    total_feedback = QualityFeedback.objects.count()
    good_feedback = QualityFeedback.objects.filter(acceptable=True).count()
    quality_rate = round((good_feedback / total_feedback) * 100, 1) if total_feedback > 0 else 0.0

    # 3. Monthly Saved Servings (Past 6 Months)
    month = timezone.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    months = []
    for _ in range(6):
        months.insert(0, month)
        month = (month - datetime.timedelta(days=1)).replace(day=1)
    totals = dict(collected_donations.filter(collected_at__gte=months[0])
                  .annotate(month=TruncMonth("collected_at")).values("month")
                  .annotate(total=Sum("servings", default=0)).values_list("month", "total"))
    monthly_labels = [m.strftime("%b %Y") for m in months]
    monthly_values = [totals.get(m, 0) for m in months]
    my_collected = collected_donations.filter(donor=request.user)
    my_servings = my_collected.aggregate(total=Sum("servings", default=0))["total"]

    context = {
        "months": list(zip(monthly_labels, monthly_values)), "maximum": max(monthly_values) or 1,
        'metrics': {
            'total_listings_saved': total_listings_saved,
            'total_servings': total_servings,
            'total_kgs': total_kgs,
            'quality_rate': quality_rate,
            'my_listings': my_collected.count(),
            'my_servings': my_servings,
        },
        'chart_data': {
            'labels': monthly_labels,
            'values': monthly_values,
        }
    }
    
    return render(request, 'analytics/report.html', context)

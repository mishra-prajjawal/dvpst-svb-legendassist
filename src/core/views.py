from django.db.models import Sum
from django.core.paginator import Paginator
import os
from django.conf import settings
from django.utils import timezone
from django.http import Http404
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from accounts.models import User, UserRole
from donations.models import Donation, DonationStatus

def home(request):
    """
    Renders the public landing page with donor leaderboard and basic impact stats.
    """
    # 1. Fetch top donors ranked by impact score, resolved by creation date for tie-breaks
    leaderboard = User.objects.filter(
        role=UserRole.DONOR,
        impact_score__gt=0
    ).order_by('-impact_score', 'created_at')[:10]

    # 2. Compute aggregate metrics
    total_users_count = User.objects.exclude(role=UserRole.ADMIN).count()
    
    collected_donations = Donation.objects.filter(status=DonationStatus.COLLECTED)
    total_servings = collected_donations.aggregate(total=Sum("servings", default=0))["total"]
    context = {
        'leaderboard': leaderboard,
        'steps': [('Post a meal', 'List the food, quantity and pickup window.'), ('Match with an NGO', 'A verified organization claims the food and contacts you.'), ('Confirm pickup', 'The recipient records collection and shares feedback.')],
        'metrics': {
            'total_servings': total_servings,
            'active_rescuers': total_users_count,
        }
    }
    return render(request, 'core/home.html', context)

@login_required
def admin_panel(request):
    """
    Oversight dashboard for NGO verification, user bans, and metrics.
    """
    if request.user.role != UserRole.ADMIN:
        raise PermissionDenied("Only administrators can access the admin dashboard.")

    # Search keyword for user directory list
    q = request.GET.get('q', '').strip()

    # 1. Fetch unverified NGOs for the approval queue
    pending_ngos = User.objects.filter(role=UserRole.NGO, is_verified=False).order_by('created_at')

    # 2. Fetch all other users for the user management directory
    users = User.objects.exclude(id=request.user.id).order_by('-created_at')
    if q:
        users = users.filter(
            username__icontains=q
        ) | users.filter(
            email__icontains=q
        ) | users.filter(
            contact_info__icontains=q
        )

    # 3. Fetch all donations for monitoring
    donations = Donation.objects.select_related('donor', 'claimed_by').all().order_by('-created_at')

    # 4. Calculate system-wide summary metrics
    total_users = User.objects.count()
    pending_verifications = pending_ngos.count()
    active_donations = Donation.objects.filter(status=DonationStatus.AVAILABLE, expiry_time__gt=timezone.now()).count()
    banned_accounts = User.objects.filter(is_banned=True).count()

    # Compute total servings rescued (database-agnostic string parsing in Python)
    collected_donations = Donation.objects.filter(status=DonationStatus.COLLECTED)
    total_servings = collected_donations.aggregate(total=Sum("servings", default=0))["total"]
    context = {
        'pending_ngos': Paginator(pending_ngos, 25).get_page(request.GET.get('pending_ngos')),
        'users': Paginator(users, 25).get_page(request.GET.get('users')),
        'donations': Paginator(donations, 25).get_page(request.GET.get('donations')),
        'q': q,
        'metrics': {
            'total_users': total_users,
            'pending_verifications': pending_verifications,
            'active_donations': active_donations,
            'banned_accounts': banned_accounts,
            'total_servings': total_servings,
        }
    }
    
    return render(request, 'core/admin_panel.html', context)

def handler404(request, exception):
    """
    Custom handler for 404 (Page Not Found) errors.
    """
    return render(request, '404.html', status=404)

def handler500(request):
    """
    Custom handler for 500 (Internal Server Error) errors.
    """
    return render(request, '500.html', status=500)

def docs_view(request):
    """
    Renders the documentation dashboard loading markdown files from the docs folder
    and rendering them dynamically using Marked.js and Mermaid.js.
    """
    docs_dir = os.path.join(settings.BASE_DIR, '..', 'docs')
    
    # List of available documentation files
    doc_files = {
        'architecture': 'architecture.md',
        'er_diagram': 'er_diagram.md',
        'dfd_diagrams': 'dfd_diagrams.md',
        'codebase_guide': 'codebase_guide.md',
    }
    
    selected_doc = request.GET.get('doc', 'architecture')
    if selected_doc not in doc_files:
        raise Http404("Documentation not found")
        
    doc_path = os.path.join(docs_dir, doc_files[selected_doc])
    
    doc_content = ""
    try:
        with open(doc_path, 'r', encoding='utf-8') as f:
            doc_content = f.read()
    except IOError:
        doc_content = f"# Error\nFailed to load documentation file: {doc_files[selected_doc]}"
        
    context = {
        'doc_content': doc_content,
        'selected_doc': selected_doc,
        'doc_menu': [
            {'id': 'architecture', 'title': 'System Architecture'},
            {'id': 'er_diagram', 'title': 'ER Diagram & Schema'},
            {'id': 'dfd_diagrams', 'title': 'Data Flow Diagrams (DFD)'},
            {'id': 'codebase_guide', 'title': 'Head-to-Toe Codebase Guide'},
        ]
    }
    return render(request, 'core/docs.html', context)

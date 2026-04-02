import base64
import segno
from io import BytesIO

from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse, HttpResponseRedirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Sum, Count
from django.contrib.auth.mixins import AccessMixin, LoginRequiredMixin
from django.views.generic import UpdateView
from django.views import View
from django.urls import reverse_lazy, reverse
from django.core.signing import Signer, BadSignature
from django.core.mail import send_mail
from django_ratelimit.decorators import ratelimit

from apps.events.models import Event, Ticket
from .models import Organization, WebhookEndpoint, OrganizationMember


class OrganizerRequiredMixin(AccessMixin):
    """Mixin that requires the user to be logged in and have is_organizer=True."""

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not request.user.is_organizer:
            messages.error(request, "You need an organizer account to access this page.")
            return redirect('dashboard')
        return super().dispatch(request, *args, **kwargs)


_PLAN_ORDER = ['free', 'starter', 'pro', 'enterprise']


class PlanLimitMixin:
    """Gating mixin — set required_plan = 'starter' | 'pro' | 'enterprise' on the view."""
    required_plan = 'free'

    def dispatch(self, request, *args, **kwargs):
        org = request.user.organizations.first()
        if not org or not org.is_plan_active():
            messages.error(request, "Your plan has expired. Please renew.")
            return redirect('billing')
        if _PLAN_ORDER.index(org.plan) < _PLAN_ORDER.index(self.required_plan):
            messages.error(
                request,
                f"This feature requires the {self.required_plan.title()} plan or higher."
            )
            return redirect('billing')
        return super().dispatch(request, *args, **kwargs)


class OrgProfileView(LoginRequiredMixin, OrganizerRequiredMixin, UpdateView):
    """Org settings: name, logo, primary_color."""
    model = Organization
    fields = ['name', 'logo', 'primary_color']
    template_name = 'core/org_settings.html'
    success_url = reverse_lazy('org_settings')

    def get_object(self, queryset=None):
        return get_object_or_404(Organization, owner=self.request.user)


class BillingView(LoginRequiredMixin, OrganizerRequiredMixin, UpdateView):
    """Billing page: show current plan, usage, and pricing table."""
    model = Organization
    fields = []
    template_name = 'core/billing.html'
    success_url = reverse_lazy('billing')

    def get_object(self, queryset=None):
        return get_object_or_404(Organization, owner=self.request.user)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        org = self.object
        ctx['org'] = org
        ctx['event_count'] = org.events.count()
        ctx['ticket_count'] = Ticket.objects.filter(event__organizer=org).count()
        limits = {'free': 2, 'starter': 10, 'pro': None, 'enterprise': None}
        ctx['event_limit'] = limits.get(org.plan)
        return ctx


# ---------------------------------------------------------------------------
# Webhook Management (P2-1) — Pro plan required
# ---------------------------------------------------------------------------

WEBHOOK_EVENT_CHOICES = [
    ('ticket.created', 'Ticket Created'),
    ('ticket.activated', 'Ticket Activated (Payment Confirmed)'),
    ('ticket.checked_in', 'Ticket Checked In'),
    ('ticket.revoked', 'Ticket Revoked'),
]


class WebhookListCreateView(LoginRequiredMixin, OrganizerRequiredMixin, PlanLimitMixin, View):
    required_plan = 'pro'

    def get(self, request):
        org = get_object_or_404(Organization, owner=request.user)
        endpoints = org.webhooks.order_by('-created_at')
        return render(request, 'core/webhooks.html', {
            'org': org,
            'endpoints': endpoints,
            'event_choices': WEBHOOK_EVENT_CHOICES,
        })

    def post(self, request):
        org = get_object_or_404(Organization, owner=request.user)
        url = request.POST.get('url', '').strip()
        selected_events = request.POST.getlist('events')
        if not url:
            messages.error(request, "URL is required.")
            return HttpResponseRedirect(reverse('webhook_list'))
        WebhookEndpoint.objects.create(organization=org, url=url, events=selected_events)
        messages.success(request, "Webhook endpoint added.")
        return HttpResponseRedirect(reverse('webhook_list'))


class WebhookDeleteView(LoginRequiredMixin, OrganizerRequiredMixin, View):
    def post(self, request, pk):
        org = get_object_or_404(Organization, owner=request.user)
        endpoint = get_object_or_404(WebhookEndpoint, pk=pk, organization=org)
        endpoint.delete()
        messages.success(request, "Webhook endpoint removed.")
        return HttpResponseRedirect(reverse('webhook_list'))


# ---------------------------------------------------------------------------
# Org Member Management (P2-6) — Pro plan required
# ---------------------------------------------------------------------------

class OrgMemberListView(LoginRequiredMixin, OrganizerRequiredMixin, PlanLimitMixin, View):
    required_plan = 'pro'

    def get(self, request):
        org = get_object_or_404(Organization, owner=request.user)
        members = org.members.select_related('user').order_by('-invited_at')
        return render(request, 'core/org_members.html', {
            'org': org,
            'members': members,
        })


class OrgMemberInviteView(LoginRequiredMixin, OrganizerRequiredMixin, PlanLimitMixin, View):
    required_plan = 'pro'

    def post(self, request):
        org = get_object_or_404(Organization, owner=request.user)
        email = request.POST.get('email', '').strip().lower()
        role = request.POST.get('role', 'scanner')
        if not email:
            messages.error(request, "Email is required.")
            return HttpResponseRedirect(reverse('org_members'))

        from .models import User
        user, created = User.objects.get_or_create(
            email=email,
            defaults={'username': email.split('@')[0], 'is_organizer': False},
        )
        member, created = OrganizationMember.objects.get_or_create(
            organization=org, user=user,
            defaults={'role': role, 'accepted': False},
        )
        if not created:
            messages.error(request, f"{email} is already a member or has a pending invite.")
            return HttpResponseRedirect(reverse('org_members'))

        signer = Signer()
        token = signer.sign(str(member.id))
        site_url = __import__('django.conf', fromlist=['settings']).settings.SITE_URL
        accept_url = f"{site_url}{reverse('org_invite_accept', args=[token])}"
        send_mail(
            f"You're invited to join {org.name} on QRify",
            f"Hi,\n\nYou've been invited to join {org.name} as a {role}.\n\nAccept your invite: {accept_url}\n\nIf you don't have a QRify account yet, you'll be prompted to set a password.",
            None,
            [email],
        )
        messages.success(request, f"Invite sent to {email}.")
        return HttpResponseRedirect(reverse('org_members'))


class OrgMemberRemoveView(LoginRequiredMixin, OrganizerRequiredMixin, View):
    def post(self, request, pk):
        org = get_object_or_404(Organization, owner=request.user)
        member = get_object_or_404(OrganizationMember, pk=pk, organization=org)
        member.delete()
        messages.success(request, "Member removed.")
        return HttpResponseRedirect(reverse('org_members'))


class OrgMemberAcceptView(View):
    """No auth required — link is signed. Sets accepted=True and logs user in."""

    def get(self, request, token):
        from django.contrib.auth import login
        signer = Signer()
        try:
            member_id = signer.unsign(token)
        except BadSignature:
            messages.error(request, "Invalid or expired invite link.")
            return redirect('home')

        member = get_object_or_404(OrganizationMember, pk=member_id)
        if not member.accepted:
            member.accepted = True
            member.save(update_fields=['accepted'])

        if not request.user.is_authenticated:
            login(request, member.user, backend='django.contrib.auth.backends.ModelBackend')
        messages.success(request, f"Welcome! You've joined {member.organization.name} as a {member.role}.")
        return redirect('dashboard')


def index(request):
    """Landing page view."""
    return render(request, 'pages/home.html')


@login_required
def dashboard(request):
    """Organizer dashboard view. Redirects attendees to the public event listing."""
    user = request.user

    if not user.is_organizer:
        return redirect('events:list')

    orgs = user.organizations.all()

    events = Event.objects.filter(organizer__in=orgs).annotate(
        sold_count=Count('tickets'),
    ).order_by('start_datetime')

    total_tickets_sold = Ticket.objects.filter(event__organizer__in=orgs).count()
    active_events_count = events.filter(is_published=True).count()

    revenue = Ticket.objects.filter(event__organizer__in=orgs).aggregate(
        total=Sum('tier__price')
    )['total'] or 0

    context = {
        'events': events,
        'total_tickets_sold': total_tickets_sold,
        'active_events_count': active_events_count,
        'revenue': revenue,
    }
    return render(request, 'pages/dashboard.html', context)


@login_required
def scanner(request):
    """Scanner interface view."""
    return render(request, 'pages/scan.html')


@ratelimit(key='ip', rate='50/h', block=True)
def public_qr_gen(request):
    """
    Public QR generator endpoint (HTMX or direct).
    Returns either an HTML snippet with the QR image or a downloadable PNG.
    """
    data = request.GET.get('data', '')

    if not data:
        return HttpResponse('<p class="text-sm text-slate-500">Enter text to generate QR</p>')

    try:
        qr = segno.make_qr(data)
        buffer = BytesIO()
        qr.save(buffer, kind='png', scale=10, dark='#0ea5e9', light='white')
        buffer.seek(0)

        img_str = base64.b64encode(buffer.getvalue()).decode()
        html = f'''
        <div class="flex flex-col items-center">
            <img src="data:image/png;base64,{img_str}" alt="QR Code" class="w-48 h-48 mb-4 bg-white p-2 rounded-lg">
            <a href="data:image/png;base64,{img_str}" download="qrcode.png"
               class="inline-flex items-center gap-2 text-sm bg-brand-500/10 hover:bg-brand-500/20 text-brand-400 px-4 py-2 rounded-md transition-colors font-medium">
                <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"></path>
                </svg>
                Download QR Code
            </a>
        </div>
        '''
        return HttpResponse(html)

    except Exception as e:
        return HttpResponse(f'<p class="text-sm text-red-400">Error: {str(e)}</p>')

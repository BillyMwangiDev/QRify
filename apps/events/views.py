import re
import uuid
import base64
import csv

from django.shortcuts import render, redirect, get_object_or_404
from django.views.generic import CreateView, UpdateView, DetailView, ListView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy, reverse
from django.views import View
from django.http import HttpResponseRedirect, HttpResponse
from django.contrib import messages
from django.core.cache import cache
from django.core.signing import BadSignature
from django.conf import settings

from celery.result import AsyncResult

from apps.core.views import OrganizerRequiredMixin
from .models import Event, TicketTier, Ticket, CheckInLog
from .forms import EventForm, TicketTierForm
from .tasks import generate_bulk_tickets
from .services import MPesaService, TicketSigner, generate_qr_image


# ---------------------------------------------------------------------------
# Event CRUD
# ---------------------------------------------------------------------------

class EventCreateView(LoginRequiredMixin, OrganizerRequiredMixin, CreateView):
    model = Event
    form_class = EventForm
    template_name = 'events/event_form.html'
    extra_context = {'form_title': 'Create New Event', 'submit_label': 'Create Event'}

    def form_valid(self, form):
        org = self.request.user.organizations.first()
        form.instance.organizer = org
        response = super().form_valid(form)
        messages.success(self.request, "Event created! Now add ticket tiers below, then publish when ready.")
        return response

    def get_success_url(self):
        return reverse('events:detail', args=[self.object.pk])


class EventUpdateView(LoginRequiredMixin, OrganizerRequiredMixin, UpdateView):
    model = Event
    form_class = EventForm
    template_name = 'events/event_form.html'
    extra_context = {'form_title': 'Edit Event', 'submit_label': 'Save Changes'}

    def get_queryset(self):
        return Event.objects.filter(organizer__in=self.request.user.organizations.all())

    def get_success_url(self):
        return reverse('events:detail', args=[self.object.pk])


class EventDetailView(LoginRequiredMixin, OrganizerRequiredMixin, DetailView):
    model = Event
    template_name = 'events/event_detail.html'
    context_object_name = 'event'

    def get_queryset(self):
        return Event.objects.filter(organizer__in=self.request.user.organizations.all())

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        event = self.object
        ctx['checked_in'] = event.tickets.filter(status='CHECKED_IN').count()
        ctx['revoked'] = event.tickets.filter(status='REVOKED').count()
        ctx['tier_form'] = TicketTierForm()
        ctx['attendees'] = event.tickets.select_related('tier').order_by('-created_at')
        return ctx


# ---------------------------------------------------------------------------
# Ticket Tier Management (HTMX)
# ---------------------------------------------------------------------------

class TierCreateView(LoginRequiredMixin, OrganizerRequiredMixin, View):
    def post(self, request, pk):
        event = get_object_or_404(Event, pk=pk, organizer__in=request.user.organizations.all())
        form = TicketTierForm(request.POST)
        if form.is_valid():
            tier = form.save(commit=False)
            tier.event = event
            tier.save()
            form = TicketTierForm()  # reset to blank form on success
        # On invalid, pass the form with errors so the template can display them
        return render(request, 'events/_tier_list.html', {
            'event': event,
            'tier_form': form,
        })


class TierDeleteView(LoginRequiredMixin, OrganizerRequiredMixin, View):
    def post(self, request, pk, tier_pk):
        event = get_object_or_404(Event, pk=pk, organizer__in=request.user.organizations.all())
        tier = get_object_or_404(TicketTier, pk=tier_pk, event=event)
        if tier.tickets.exists():
            # Return partial with error message embedded
            return render(request, 'events/_tier_list.html', {
                'event': event,
                'tier_form': TicketTierForm(),
                'tier_error': f"Cannot delete '{tier.name}' — tickets already sold.",
            })
        tier.delete()
        return render(request, 'events/_tier_list.html', {
            'event': event,
            'tier_form': TicketTierForm(),
        })


# ---------------------------------------------------------------------------
# Bulk Ticket Upload
# ---------------------------------------------------------------------------

class EventBulkUploadView(LoginRequiredMixin, OrganizerRequiredMixin, View):
    def post(self, request, pk):
        event = get_object_or_404(Event, pk=pk, organizer__in=request.user.organizations.all())
        csv_file = request.FILES.get('csv_file')

        if not csv_file:
            messages.error(request, "No file uploaded.")
            return HttpResponseRedirect(reverse('events:detail', args=[pk]))

        if not csv_file.name.endswith('.csv'):
            messages.error(request, "File must be a CSV.")
            return HttpResponseRedirect(reverse('events:detail', args=[pk]))

        file_data = csv_file.read().decode('utf-8')
        task = generate_bulk_tickets.delay(str(event.id), file_data)
        cache.set(f'bulk_task_{event.id}', task.id, timeout=3600)

        messages.success(request, "Bulk generation started! Tickets will be emailed to attendees.")
        return HttpResponseRedirect(reverse('events:detail', args=[pk]))


# ---------------------------------------------------------------------------
# M-Pesa Payment (Organizer Test)
# ---------------------------------------------------------------------------

class EventMPesaPayView(LoginRequiredMixin, OrganizerRequiredMixin, View):
    def post(self, request, pk):
        # Fix 3: scope to organizer's own events
        event = get_object_or_404(Event, pk=pk, organizer__in=request.user.organizations.all())
        phone = request.POST.get('phone', '').strip()
        tier_id = request.POST.get('tier_id', '').strip()

        if not phone:
            messages.error(request, "Phone number is required.")
            return HttpResponseRedirect(reverse('events:detail', args=[pk]))

        # Fix 5: validate phone format
        if not re.match(r'^2547\d{8}$', phone):
            messages.error(request, "Phone must be in format 2547XXXXXXXX (12 digits).")
            return HttpResponseRedirect(reverse('events:detail', args=[pk]))

        amount = 100  # fallback
        if tier_id:
            tier = event.tiers.filter(id=tier_id).first()
            if tier:
                amount = int(tier.price)

        try:
            MPesaService.initiate_stk_push(
                phone_number=phone,
                amount=amount,
                account_reference=f"Evt-{str(event.id)[:8]}",
                transaction_desc=f"Ticket-{event.title[:13]}",
            )
            messages.success(request, f"M-Pesa STK Push sent to {phone}. Check your phone to complete payment.")
        except Exception as e:
            messages.error(request, f"Payment initiation failed: {str(e)}")

        return HttpResponseRedirect(reverse('events:detail', args=[pk]))


# ---------------------------------------------------------------------------
# Public Event Listing
# ---------------------------------------------------------------------------

class PublicEventListView(ListView):
    model = Event
    template_name = 'events/event_list.html'
    context_object_name = 'events'

    def get_queryset(self):
        return Event.objects.filter(is_published=True).prefetch_related('tiers').order_by('start_datetime')


# ---------------------------------------------------------------------------
# Ticket Purchase (Login Required)
# ---------------------------------------------------------------------------

class TicketPurchaseView(LoginRequiredMixin, View):
    def get(self, request, pk):
        event = get_object_or_404(Event, pk=pk, is_published=True)
        return render(request, 'events/event_buy.html', {'event': event})

    def post(self, request, pk):
        event = get_object_or_404(Event, pk=pk, is_published=True)
        tier_id = request.POST.get('tier_id', '').strip()
        phone = request.POST.get('phone', '').strip()

        if not tier_id or not phone:
            messages.error(request, "Please select a tier and provide your M-Pesa phone number.")
            return render(request, 'events/event_buy.html', {'event': event})

        # Fix 5: validate phone format
        if not re.match(r'^2547\d{8}$', phone):
            messages.error(request, "Phone must be in format 2547XXXXXXXX (12 digits).")
            return render(request, 'events/event_buy.html', {'event': event})

        tier = get_object_or_404(TicketTier, pk=tier_id, event=event)

        # Fix 4: check for sold-out tier
        if tier.tickets.filter(status__in=['ACTIVE', 'PENDING', 'CHECKED_IN']).count() >= tier.allocation:
            messages.error(request, f"Sorry, '{tier.name}' is sold out.")
            return render(request, 'events/event_buy.html', {'event': event})

        if Ticket.objects.filter(event=event, attendee_email=request.user.email).exists():
            messages.error(request, "You already have a ticket for this event.")
            return render(request, 'events/event_buy.html', {'event': event})

        # Fix 2: create PENDING ticket before calling STK Push
        signer = TicketSigner()
        ticket_id = uuid.uuid4()
        signed_token = signer.sign(ticket_id)
        ticket = Ticket.objects.create(
            id=ticket_id,
            event=event,
            tier=tier,
            attendee_email=request.user.email,
            attendee_name=request.user.get_full_name() or request.user.username,
            attendee_phone=phone,
            unique_token=signed_token,
            status='PENDING',
        )

        try:
            result = MPesaService.initiate_stk_push(
                phone_number=phone,
                amount=int(tier.price),
                account_reference=str(ticket.id)[:12],
                transaction_desc=f"Ticket-{event.title[:13]}",
            )
            # Store CheckoutRequestID → ticket.id in cache so the callback can activate it
            checkout_id = result.get('CheckoutRequestID', '')
            if checkout_id:
                cache.set(f'mpesa_checkout_{checkout_id}', str(ticket.id), timeout=3600)
            # Redirect to ticket verify page so attendee can see their pending ticket
            return redirect(reverse('events:ticket_verify', args=[signed_token]))
        except Exception as e:
            ticket.delete()
            messages.error(request, f"Payment initiation failed: {str(e)}")

        return render(request, 'events/event_buy.html', {'event': event})


# ---------------------------------------------------------------------------
# Public Ticket Verification (P1-2)
# ---------------------------------------------------------------------------

class TicketVerifyView(View):
    """Public page to verify a ticket's authenticity. No login required."""

    def get(self, request, token):
        signer = TicketSigner()
        try:
            ticket_id = signer.unsign(token)
        except BadSignature:
            return render(request, 'events/ticket_verify.html', {'tampered': True})

        ticket = get_object_or_404(
            Ticket.objects.select_related('event', 'tier', 'event__organizer'),
            id=ticket_id,
        )

        # Generate inline QR code as base64 PNG
        qr_buf = generate_qr_image(token)
        qr_b64 = base64.b64encode(qr_buf.getvalue()).decode()

        # Mask email for privacy: show first 3 chars + ***@domain.com
        email = ticket.attendee_email
        try:
            local, domain = email.split('@', 1)
            masked_email = local[:3] + '***@' + domain
        except ValueError:
            masked_email = email

        return render(request, 'events/ticket_verify.html', {
            'ticket': ticket,
            'qr_b64': qr_b64,
            'masked_email': masked_email,
            'tampered': False,
        })


# ---------------------------------------------------------------------------
# Attendee CSV Export (P1-5)
# ---------------------------------------------------------------------------

class AttendeeExportView(LoginRequiredMixin, OrganizerRequiredMixin, View):
    """Download all attendees for an event as a CSV file. Starter+ plan required."""

    def get(self, request, pk):
        event = get_object_or_404(Event, pk=pk, organizer__in=request.user.organizations.all())

        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="attendees_{event.id}.csv"'

        writer = csv.writer(response)
        writer.writerow(['Name', 'Email', 'Phone', 'Tier', 'Status', 'Purchased At', 'Checked In'])

        for ticket in event.tickets.select_related('tier').order_by('created_at'):
            checked_in_time = ''
            if ticket.status == 'CHECKED_IN':
                log = ticket.logs.filter(result='SUCCESS').order_by('timestamp').last()
                if log:
                    checked_in_time = log.timestamp.strftime('%Y-%m-%d %H:%M:%S')
            writer.writerow([
                ticket.attendee_name,
                ticket.attendee_email,
                ticket.attendee_phone,
                ticket.tier.name,
                ticket.status,
                ticket.created_at.strftime('%Y-%m-%d %H:%M:%S'),
                checked_in_time,
            ])

        return response


# ---------------------------------------------------------------------------
# Real-Time Check-In Dashboard (P1-4)
# ---------------------------------------------------------------------------

class EventCheckInDashboardView(LoginRequiredMixin, OrganizerRequiredMixin, View):
    """Full check-in dashboard page. Pro plan required."""

    def get(self, request, pk):
        event = get_object_or_404(Event, pk=pk, organizer__in=request.user.organizations.all())
        return render(request, 'events/checkin_dashboard.html', {'event': event})


class EventCheckInStatsView(LoginRequiredMixin, OrganizerRequiredMixin, View):
    """HTMX partial polled every 3s to update check-in stats."""

    def get(self, request, pk):
        event = get_object_or_404(Event, pk=pk, organizer__in=request.user.organizations.all())
        total = event.tickets.count()
        checked_in = event.tickets.filter(status='CHECKED_IN').count()
        active = event.tickets.filter(status='ACTIVE').count()
        pending = event.tickets.filter(status='PENDING').count()
        revoked = event.tickets.filter(status='REVOKED').count()
        recent_logs = (
            CheckInLog.objects.filter(ticket__event=event)
            .select_related('ticket', 'ticket__tier', 'scanned_by')
            .order_by('-timestamp')[:20]
        )
        progress_pct = int(checked_in / total * 100) if total else 0
        return render(request, 'events/_checkin_stats.html', {
            'event': event,
            'total': total,
            'checked_in': checked_in,
            'active': active,
            'pending': pending,
            'revoked': revoked,
            'recent_logs': recent_logs,
            'progress_pct': progress_pct,
        })


# ---------------------------------------------------------------------------
# Bulk Upload Progress (P1-7c)
# ---------------------------------------------------------------------------

class BulkUploadStatusView(LoginRequiredMixin, OrganizerRequiredMixin, View):
    """Returns HTMX fragment with Celery task status for bulk upload."""

    def get(self, request, pk):
        event = get_object_or_404(Event, pk=pk, organizer__in=request.user.organizations.all())
        task_id = cache.get(f'bulk_task_{event.id}')
        if not task_id:
            return HttpResponse('')  # No task running
        result = AsyncResult(task_id)
        status = result.status   # PENDING, STARTED, SUCCESS, FAILURE
        info = result.result if result.ready() else None
        return render(request, 'events/_bulk_status.html', {
            'status': status,
            'info': info,
            'event': event,
        })


# ---------------------------------------------------------------------------
# Ticket QR Download (public — token is self-authenticating)
# ---------------------------------------------------------------------------

class TicketQRDownloadView(View):
    """Returns the QR code PNG for a ticket as a file download."""

    def get(self, request, token):
        signer = TicketSigner()
        try:
            ticket_id = signer.unsign(token)
        except BadSignature:
            return HttpResponse("Invalid ticket token.", status=400)

        ticket = get_object_or_404(Ticket.objects.select_related('event'), id=ticket_id)
        qr_buf = generate_qr_image(token)
        safe_title = re.sub(r'[^\w\-]', '_', ticket.event.title[:30])
        filename = f"ticket-{safe_title}-{str(ticket.id)[:8]}.png"
        response = HttpResponse(qr_buf.getvalue(), content_type='image/png')
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        return response


# ---------------------------------------------------------------------------
# My Tickets (attendee view of all their tickets)
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Ticket Revocation (P2-3)
# ---------------------------------------------------------------------------

class TicketRevokeView(LoginRequiredMixin, OrganizerRequiredMixin, View):
    """POST: revoke a ticket. Only available to event organizer owner."""

    def post(self, request, pk, ticket_pk):
        event = get_object_or_404(Event, pk=pk, organizer__in=request.user.organizations.all())
        ticket = get_object_or_404(Ticket, pk=ticket_pk, event=event)

        if ticket.status == 'REVOKED':
            messages.error(request, "Ticket is already revoked.")
            return HttpResponseRedirect(reverse('events:detail', args=[pk]))

        ticket.status = 'REVOKED'
        ticket.save(update_fields=['status'])
        CheckInLog.objects.create(
            ticket=ticket,
            scanned_by=request.user,
            result='INVALID',
            gate_id='ORGANIZER',
        )
        messages.success(request, f"Ticket for {ticket.attendee_name or ticket.attendee_email} has been revoked.")
        return HttpResponseRedirect(reverse('events:detail', args=[pk]))


class MyTicketsView(LoginRequiredMixin, View):
    """Shows all tickets belonging to the logged-in user."""

    def get(self, request):
        tickets = (
            Ticket.objects.filter(attendee_email=request.user.email)
            .select_related('event', 'tier')
            .order_by('-created_at')
        )
        return render(request, 'events/my_tickets.html', {'tickets': tickets})



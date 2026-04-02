import uuid
import base64
import logging
from celery import shared_task
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.conf import settings
from .models import Event, Ticket
from .services import TicketSigner, generate_qr_image
from .sms import send_ticket_sms
import csv
from io import StringIO

logger = logging.getLogger(__name__)


@shared_task
def generate_bulk_tickets(event_id, csv_content):
    """
    Parses CSV content, creates tickets, generates QRs, and emails them.
    CSV Format expected: name, email, tier_name (optional)
    """
    try:
        event = Event.objects.get(id=event_id)
    except Event.DoesNotExist:
        return "Event not found"

    file = StringIO(csv_content)
    reader = csv.DictReader(file)

    generated_count = 0
    signer = TicketSigner()

    for row in reader:
        email = row.get('email', '').strip()
        name = row.get('name', '').strip()
        tier_name = row.get('tier_name', '').strip()
        phone = row.get('phone', '').strip()

        if not email:
            continue

        # Skip duplicates (one ticket per email per event)
        if Ticket.objects.filter(event=event, attendee_email=email).exists():
            continue

        # Find tier
        tier = None
        if tier_name:
            tier = event.tiers.filter(name=tier_name).first()
        if not tier:
            tier = event.tiers.first()
        if not tier:
            continue  # No tiers defined

        # Generate a unique UUID and sign it BEFORE creating the ticket to avoid
        # the "pending" unique_token race condition on concurrent bulk uploads.
        ticket_id = uuid.uuid4()
        signed_token = signer.sign(ticket_id)

        ticket = Ticket.objects.create(
            id=ticket_id,
            event=event,
            tier=tier,
            attendee_email=email,
            attendee_name=name,
            attendee_phone=phone,
            unique_token=signed_token,
        )

        # Generate QR image and save to ticket
        qr_file = generate_qr_image(signed_token)
        ticket.qr_code_image.save(f"qr_{ticket.id}.png", qr_file, save=True)

        # Send HTML email with QR code attached
        site_url = getattr(settings, 'SITE_URL', 'http://localhost:8000')
        verify_url = f"{site_url}/events/tickets/{signed_token}/verify/"
        org = event.organizer
        qr_b64 = base64.b64encode(qr_file.getvalue()).decode()
        email_ctx = {
            'org_name': org.name,
            'org_logo_url': org.logo.url if org.logo else '',
            'primary_color': org.primary_color or '#0ea5e9',
            'attendee_name': name or 'there',
            'event_title': event.title,
            'event_date': event.start_datetime.strftime('%B %d, %Y at %H:%M'),
            'event_location': event.location,
            'tier_name': tier.name,
            'qr_b64': qr_b64,
            'verify_url': verify_url,
        }
        html_body = render_to_string('emails/ticket_confirmation.html', email_ctx)
        plain_body = (
            f"Hi {name or 'there'},\n\n"
            f"Here is your ticket for {event.title}.\n"
            f"Date: {email_ctx['event_date']}\nLocation: {event.location}\nTier: {tier.name}\n\n"
            f"Verify at: {verify_url}\n\nThank you!"
        )
        subject = f"Your Ticket – {event.title}"
        email_msg = EmailMultiAlternatives(subject, plain_body, to=[email])
        email_msg.attach_alternative(html_body, 'text/html')
        qr_file.seek(0)
        email_msg.attach(f"ticket_{ticket.id}.png", qr_file.read(), 'image/png')
        email_msg.send()

        # Send SMS confirmation if phone provided
        if phone:
            send_ticket_sms(
                phone=phone,
                attendee_name=name,
                event_title=event.title,
                verify_url=verify_url,
            )

        generated_count += 1

    return f"Generated {generated_count} tickets for Event '{event.title}'"


@shared_task
def send_webhook(org_id, event_type, payload):
    """Async Celery wrapper for webhook dispatch — never blocks request/response."""
    from apps.core.models import Organization
    from apps.core.webhooks import dispatch_webhook
    try:
        org = Organization.objects.get(id=org_id)
        dispatch_webhook(org, event_type, payload)
    except Organization.DoesNotExist:
        logger.warning(f"send_webhook: org {org_id} not found")

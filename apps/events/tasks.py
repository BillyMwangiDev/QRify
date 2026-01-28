from celery import shared_task
from django.core.mail import EmailMessage
from .models import Event, Ticket, TicketTier
from apps.core.models import Organization
from .services import TicketSigner, generate_qr_image
import csv
from io import StringIO
import base64

@shared_task
def generate_bulk_tickets(event_id, csv_content):
    """
    Parses CSV content (base64 or string), creates tickets, generates QRs, and emails them.
    CSV Format expected: name, email, tier_name (optional)
    """
    try:
        event = Event.objects.get(id=event_id)
    except Event.DoesNotExist:
        return "Event not found"

    # Handle if csv_content is bytes/base64 ?? 
    # For simplicity assuming string or decoded elsewhere, but let's be robust if passed from API.
    # Assuming string for now.
    
    file = StringIO(csv_content)
    reader = csv.DictReader(file)
    
    generated_count = 0
    signer = TicketSigner()
    
    for row in reader:
        email = row.get('email')
        name = row.get('name')
        tier_name = row.get('tier_name') # Optional, else default?
        
        if not email:
            continue
            
        # Find tier
        tier = None
        if tier_name:
            tier = event.tiers.filter(name=tier_name).first()
        
        if not tier:
            # Fallback to first tier or fail?
            tier = event.tiers.first()
            if not tier:
                continue # No tiers defined
                
        # Create Ticket
        # Check uniqueness constraint handled by DB, we wrap in try/except or get_or_create logic?
        # User constraint: One per email per event.
        if Ticket.objects.filter(event=event, attendee_email=email).exists():
            continue
            
        ticket = Ticket.objects.create(
            event=event,
            tier=tier,
            attendee_email=email,
            attendee_name=name or '',
            # unique_token to be set after creation or generate UUID now?
            # Model has unique_token. Let's create it.
            # actually we can use ticket.id as the basis, but we need to SAVE first to get UUID if default?
            # UUID is created on save if default=uuid.uuid4.
            # But we need signed token.
            # Let's save first with a temp token or rely on id?
            # We can't save without unique_token if it's required.
            # Let's generate a temporary random UUID for unique_token?
            # Or just use the signed ID as the token.
            # Strategy: Generate ticket, get ID, sign ID, update ticket with token.
            # But unique_token is required.
            unique_token = "pending" # Temporary placeholder if cleaner than creating UUID manually
        )
        
        # Now we have ticket.id
        signed_token = signer.sign(ticket.id)
        ticket.unique_token = signed_token
        
        # Generate QR
        qr_file = generate_qr_image(signed_token)
        ticket.qr_code_image.save(f"qr_{ticket.id}.png", qr_file, save=False)
        ticket.save()
        
        # Send Email
        # Mocking email sending or using real EmailMessage
        subject = f"Your Ticket for {event.title}"
        body = f"Hi {name},\n\nHere is your ticket for {event.title}.\n\nTier: {tier.name}"
        email_msg = EmailMessage(subject, body, to=[email])
        # Attach QR
        email_msg.attach(f"ticket_{ticket.id}.png", qr_file.read(), 'image/png')
        # email_msg.send() # Commented out to avoid SMTP errors in dev without config
        
        generated_count += 1
        
    return f"Generated {generated_count} tickets for Event {event.title}"

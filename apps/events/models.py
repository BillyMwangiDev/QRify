import uuid
from django.db import models
from django.conf import settings # Best practice to refer to user model

class Event(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # Organization is in 'core', but we might need to import it or use string reference if circular.
    # We will assume core is accessible.
    organizer = models.ForeignKey('core.Organization', on_delete=models.CASCADE, related_name='events')
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default='')
    start_datetime = models.DateTimeField()
    end_datetime = models.DateTimeField()
    location = models.CharField(max_length=255)
    capacity = models.PositiveIntegerField()
    is_published = models.BooleanField(default=False)
    
    def __str__(self):
        return self.title

class TicketTier(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='tiers')
    name = models.CharField(max_length=100)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    allocation = models.PositiveIntegerField()
    features = models.JSONField(default=dict, blank=True)

    def __str__(self):
        return f"{self.event.title} - {self.name}"

class Ticket(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('ACTIVE', 'Active'),
        ('CHECKED_IN', 'Checked In'),
        ('REVOKED', 'Revoked'),
    ]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='tickets')
    tier = models.ForeignKey(TicketTier, on_delete=models.CASCADE, related_name='tickets')
    attendee_email = models.EmailField()
    attendee_name = models.CharField(max_length=255, blank=True)
    unique_token = models.CharField(max_length=255, unique=True, db_index=True) # Signed token hash or full token? Usually hash if long.
    # The requirement says "unique_token (Secure Hash/UUID)". We Store the unique ID here?
    # The cryptographically signed token contains the ID.
    # We need to verify signature. We shouldn't store the full JWT if it expires?
    # But usually we store the underlying ID that was signed. 
    # Let's say unique_token IS the reliable ID we look up.
    
    attendee_phone = models.CharField(max_length=20, blank=True)
    qr_code_image = models.ImageField(upload_to='qrcodes/', blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='ACTIVE')
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = [('event', 'attendee_email')] # As per constraint suggestion

    def __str__(self):
        return f"{self.id} - {self.attendee_email}"

class CheckInLog(models.Model):
    RESULT_CHOICES = [
        ('SUCCESS', 'Success'),
        ('DUPLICATE', 'Duplicate'),
        ('INVALID', 'Invalid'), # e.g. revoked or wrong event
        ('ERROR', 'Error'),
    ]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name='logs', null=True, blank=True)
    scanned_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    gate_id = models.CharField(max_length=50, blank=True)
    result = models.CharField(max_length=20, choices=RESULT_CHOICES)
    
    # If invalid token, we might not have a ticket.
    # But usually we log raw data if needed? keeping it simple.

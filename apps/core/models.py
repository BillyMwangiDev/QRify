import uuid
import secrets
from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone

class User(AbstractUser):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    is_organizer = models.BooleanField(default=False)
    is_attendee = models.BooleanField(default=True)
    
    # Resolving clashes with default auth groups/permissions
    groups = models.ManyToManyField(
        'auth.Group',
        verbose_name='groups',
        blank=True,
        help_text='The groups this user belongs to.',
        related_name="core_user_set",
        related_query_name="user",
    )
    user_permissions = models.ManyToManyField(
        'auth.Permission',
        verbose_name='user permissions',
        blank=True,
        help_text='Specific permissions for this user.',
        related_name="core_user_set",
        related_query_name="user",
    )

class Organization(models.Model):
    PLAN_CHOICES = [('free', 'Free'), ('starter', 'Starter'), ('pro', 'Pro'), ('enterprise', 'Enterprise')]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='organizations')
    api_key = models.CharField(max_length=255, unique=True, help_text="API Key for external integrations")
    logo = models.ImageField(upload_to='org_logos/', null=True, blank=True)
    primary_color = models.CharField(max_length=7, default="#0ea5e9", help_text="Hex code")
    plan = models.CharField(max_length=20, choices=PLAN_CHOICES, default='free')
    plan_expires_at = models.DateTimeField(null=True, blank=True)
    stripe_customer_id = models.CharField(max_length=255, blank=True)

    def save(self, *args, **kwargs):
        if not self.api_key:
            self.api_key = secrets.token_urlsafe(32)
        super().save(*args, **kwargs)

    def is_plan_active(self):
        if self.plan == 'free':
            return True
        return bool(self.plan_expires_at and self.plan_expires_at > timezone.now())

    def can_create_event(self):
        limits = {'free': 2, 'starter': 10}
        limit = limits.get(self.plan)
        return limit is None or self.events.count() < limit

    def __str__(self):
        return self.name


class WebhookEndpoint(models.Model):
    SUPPORTED_EVENTS = [
        'ticket.created',
        'ticket.activated',
        'ticket.checked_in',
        'ticket.revoked',
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name='webhooks')
    url = models.URLField(max_length=500)
    events = models.JSONField(default=list, help_text="List of event types to subscribe to")
    secret = models.CharField(max_length=64, help_text="HMAC secret for signature verification")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.secret:
            self.secret = secrets.token_hex(32)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.organization.name} → {self.url}"


class OrganizationMember(models.Model):
    ROLE_CHOICES = [('scanner', 'Scanner'), ('manager', 'Manager')]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name='members')
    user = models.ForeignKey('core.User', on_delete=models.CASCADE, related_name='org_memberships')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='scanner')
    accepted = models.BooleanField(default=False)
    invited_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [('organization', 'user')]

    def __str__(self):
        return f"{self.user} in {self.organization} ({self.role})"

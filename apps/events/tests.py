"""
Basic tests for QRify core event ticketing functionality.
Run with: pytest
"""
import json
import uuid
import pytest
from unittest.mock import patch
from django.test import TestCase, Client
from django.urls import reverse
from django.core.cache import cache
from django.core.signing import BadSignature

from apps.core.models import User, Organization
from apps.events.models import Event, TicketTier, Ticket
from apps.events.services import TicketSigner, generate_qr_image
from apps.events.tasks import generate_bulk_tickets


# ---------------------------------------------------------------------------
# Fixtures / Helpers
# ---------------------------------------------------------------------------

def make_org_and_user():
    """Helper: create an organizer user with an organization."""
    user = User.objects.create_user(
        username='testorg',
        email='org@example.com',
        password='testpass123',
        is_organizer=True,
    )
    org = Organization.objects.create(
        name="Test Org",
        owner=user,
        api_key='test-api-key-1234',
    )
    return user, org


def make_event(org):
    from datetime import datetime, timezone, timedelta
    start = datetime.now(timezone.utc) + timedelta(days=7)
    end = start + timedelta(hours=3)
    return Event.objects.create(
        organizer=org,
        title='Test Concert',
        description='A test event',
        start_datetime=start,
        end_datetime=end,
        location='Nairobi',
        capacity=100,
        is_published=True,
    )


def make_tier(event):
    return TicketTier.objects.create(
        event=event,
        name='General',
        price='500.00',
        allocation=100,
    )


# ---------------------------------------------------------------------------
# Unit Tests
# ---------------------------------------------------------------------------

class TestTicketSigner(TestCase):
    def test_sign_and_unsign_roundtrip(self):
        """Signing a UUID and then unsigning returns the original string."""
        signer = TicketSigner()
        ticket_id = uuid.uuid4()
        signed = signer.sign(ticket_id)
        result = signer.unsign(signed)
        assert result == str(ticket_id)

    def test_tampered_token_raises_bad_signature(self):
        """A tampered token should raise BadSignature."""
        signer = TicketSigner()
        ticket_id = uuid.uuid4()
        signed = signer.sign(ticket_id)
        tampered = signed + 'x'
        with pytest.raises(BadSignature):
            signer.unsign(tampered)

    def test_generate_qr_image_returns_bytes(self):
        """generate_qr_image should return a non-empty BytesIO."""
        buf = generate_qr_image('hello-world')
        data = buf.read()
        assert len(data) > 0


# ---------------------------------------------------------------------------
# API Tests
# ---------------------------------------------------------------------------

class TestScanTicketAPI(TestCase):
    def setUp(self):
        self.client = Client()
        self.user, self.org = make_org_and_user()
        self.event = make_event(self.org)
        self.tier = make_tier(self.event)
        self.client.login(username='testorg', password='testpass123')

        # Create a signed ticket
        signer = TicketSigner()
        ticket_id = uuid.uuid4()
        signed_token = signer.sign(ticket_id)
        self.ticket = Ticket.objects.create(
            id=ticket_id,
            event=self.event,
            tier=self.tier,
            attendee_email='attendee@example.com',
            attendee_name='Jane Doe',
            unique_token=signed_token,
        )
        self.signed_token = signed_token

    def test_valid_ticket_checkin(self):
        """POST with a valid token should return 200 and mark ticket CHECKED_IN."""
        response = self.client.post(
            reverse('scan-ticket'),
            data={'token': self.signed_token},
            content_type='application/json',
        )
        assert response.status_code == 200
        data = response.json()
        assert data['status'] == 'valid'
        self.ticket.refresh_from_db()
        assert self.ticket.status == 'CHECKED_IN'

    def test_duplicate_scan_returns_409(self):
        """Scanning an already checked-in ticket should return 409."""
        self.ticket.status = 'CHECKED_IN'
        self.ticket.save()
        response = self.client.post(
            reverse('scan-ticket'),
            data={'token': self.signed_token},
            content_type='application/json',
        )
        assert response.status_code == 409
        assert response.json()['status'] == 'duplicate'

    def test_revoked_ticket_returns_403(self):
        """Scanning a revoked ticket should return 403."""
        self.ticket.status = 'REVOKED'
        self.ticket.save()
        response = self.client.post(
            reverse('scan-ticket'),
            data={'token': self.signed_token},
            content_type='application/json',
        )
        assert response.status_code == 403
        assert response.json()['status'] == 'revoked'

    def test_invalid_token_returns_403(self):
        """A tampered/invalid token should return 403."""
        response = self.client.post(
            reverse('scan-ticket'),
            data={'token': 'invalid:token:garbage'},
            content_type='application/json',
        )
        assert response.status_code == 403

    def test_wrong_event_returns_403(self):
        """Scanning with wrong event_id should return 403."""
        wrong_event_id = str(uuid.uuid4())
        response = self.client.post(
            reverse('scan-ticket'),
            data={'token': self.signed_token, 'event_id': wrong_event_id},
            content_type='application/json',
        )
        assert response.status_code == 403


# ---------------------------------------------------------------------------
# Task Tests
# ---------------------------------------------------------------------------

class TestBulkUploadTask(TestCase):
    def setUp(self):
        _, self.org = make_org_and_user()
        self.event = make_event(self.org)
        make_tier(self.event)

    def test_bulk_upload_creates_tickets(self):
        """generate_bulk_tickets should create one ticket per valid CSV row."""
        csv_content = "email,name,tier_name\ntest1@example.com,Alice,General\ntest2@example.com,Bob,General\n"
        result = generate_bulk_tickets(str(self.event.id), csv_content)
        assert Ticket.objects.filter(event=self.event).count() == 2
        assert '2' in result

    def test_bulk_upload_skips_duplicates(self):
        """Running the task twice for the same emails should not create duplicates."""
        csv_content = "email,name\ndup@example.com,User\n"
        generate_bulk_tickets(str(self.event.id), csv_content)
        generate_bulk_tickets(str(self.event.id), csv_content)
        assert Ticket.objects.filter(event=self.event, attendee_email='dup@example.com').count() == 1

    def test_bulk_upload_skips_rows_without_email(self):
        """Rows with no email should be silently skipped."""
        csv_content = "email,name\n,NoEmail\nvalid@example.com,Valid\n"
        generate_bulk_tickets(str(self.event.id), csv_content)
        assert Ticket.objects.filter(event=self.event).count() == 1


# ---------------------------------------------------------------------------
# Purchase Flow Tests
# ---------------------------------------------------------------------------

def make_attendee():
    """Helper: create a regular (attendee) user."""
    return User.objects.create_user(
        username='attendee1',
        email='attendee1@example.com',
        password='attendeepass123',
        is_organizer=False,
    )


class TestTicketPurchaseView(TestCase):
    def setUp(self):
        self.client = Client()
        _, self.org = make_org_and_user()
        self.event = make_event(self.org)
        self.tier = make_tier(self.event)
        self.attendee = make_attendee()
        self.client.login(username='attendee1', password='attendeepass123')

    @patch('apps.events.views.MPesaService.initiate_stk_push')
    def test_purchase_creates_pending_ticket(self, mock_stk):
        """POST to buy view should create a PENDING ticket before STK Push."""
        mock_stk.return_value = {
            'CheckoutRequestID': 'test-checkout-001',
            'ResponseCode': '0',
        }
        response = self.client.post(
            reverse('events:buy', args=[self.event.pk]),
            data={'tier_id': str(self.tier.pk), 'phone': '254712345678'},
        )
        ticket = Ticket.objects.filter(event=self.event, attendee_email=self.attendee.email).first()
        assert ticket is not None
        assert ticket.status == 'PENDING'
        mock_stk.assert_called_once()

    @patch('apps.events.views.MPesaService.initiate_stk_push')
    def test_purchase_sold_out_tier_returns_error(self, mock_stk):
        """When tier is fully allocated, purchase should be rejected."""
        # Fill up the tier with ACTIVE tickets from other users
        signer = TicketSigner()
        for i in range(self.tier.allocation):
            tid = uuid.uuid4()
            Ticket.objects.create(
                id=tid,
                event=self.event,
                tier=self.tier,
                attendee_email=f'extra{i}@example.com',
                unique_token=signer.sign(tid),
                status='ACTIVE',
            )
        response = self.client.post(
            reverse('events:buy', args=[self.event.pk]),
            data={'tier_id': str(self.tier.pk), 'phone': '254712345678'},
        )
        assert Ticket.objects.filter(event=self.event, attendee_email=self.attendee.email).count() == 0
        mock_stk.assert_not_called()

    @patch('apps.events.views.MPesaService.initiate_stk_push')
    def test_purchase_invalid_phone_returns_error(self, mock_stk):
        """Phone number not matching 2547XXXXXXXX should be rejected."""
        response = self.client.post(
            reverse('events:buy', args=[self.event.pk]),
            data={'tier_id': str(self.tier.pk), 'phone': '07123456789'},
        )
        assert Ticket.objects.filter(event=self.event).count() == 0
        mock_stk.assert_not_called()


# ---------------------------------------------------------------------------
# M-Pesa Callback Tests
# ---------------------------------------------------------------------------

class TestMPesaCallbackView(TestCase):
    def setUp(self):
        self.client = Client()
        _, self.org = make_org_and_user()
        self.event = make_event(self.org)
        self.tier = make_tier(self.event)

        signer = TicketSigner()
        ticket_id = uuid.uuid4()
        self.signed_token = signer.sign(ticket_id)
        self.ticket = Ticket.objects.create(
            id=ticket_id,
            event=self.event,
            tier=self.tier,
            attendee_email='buyer@example.com',
            attendee_name='Buyer',
            unique_token=self.signed_token,
            status='PENDING',
        )
        self.checkout_id = 'ws_CO_test_12345'
        cache.set(f'mpesa_checkout_{self.checkout_id}', str(self.ticket.id), timeout=3600)

    @patch('apps.events.api.MPesaCallbackView._send_ticket_email')
    def test_mpesa_callback_activates_ticket(self, mock_email):
        """Callback with ResultCode=0 should activate the PENDING ticket."""
        payload = {
            'Body': {
                'stkCallback': {
                    'MerchantRequestID': 'merchant-001',
                    'CheckoutRequestID': self.checkout_id,
                    'ResultCode': 0,
                    'ResultDesc': 'The service request is processed successfully.',
                }
            }
        }
        response = self.client.post(
            reverse('mpesa-callback'),
            data=json.dumps(payload),
            content_type='application/json',
        )
        assert response.status_code == 200
        self.ticket.refresh_from_db()
        assert self.ticket.status == 'ACTIVE'
        mock_email.assert_called_once_with(str(self.ticket.id))

    def test_mpesa_callback_failure_does_not_activate(self):
        """Callback with non-zero ResultCode should NOT activate the ticket."""
        payload = {
            'Body': {
                'stkCallback': {
                    'CheckoutRequestID': self.checkout_id,
                    'ResultCode': 1032,
                    'ResultDesc': 'Request cancelled by user.',
                }
            }
        }
        response = self.client.post(
            reverse('mpesa-callback'),
            data=json.dumps(payload),
            content_type='application/json',
        )
        assert response.status_code == 200
        self.ticket.refresh_from_db()
        assert self.ticket.status == 'PENDING'


# ---------------------------------------------------------------------------
# EventViewSet Ownership Tests
# ---------------------------------------------------------------------------

class TestEventViewSetOwnership(TestCase):
    def setUp(self):
        self.client = Client()
        self.user, self.org = make_org_and_user()
        self.event = make_event(self.org)

        # A second user who does NOT own the event
        self.other_user = User.objects.create_user(
            username='other_org',
            email='other@example.com',
            password='otherpass123',
            is_organizer=True,
        )
        Organization.objects.create(
            name='Other Org',
            owner=self.other_user,
            api_key='other-api-key-9999',
        )

    def test_owner_can_update_event(self):
        """Event owner should be able to PATCH their own event via API (session auth)."""
        self.client.login(username='testorg', password='testpass123')
        response = self.client.patch(
            reverse('event-api-detail', args=[self.event.pk]),
            data=json.dumps({'title': 'Updated Title'}),
            content_type='application/json',
        )
        assert response.status_code == 200

    def test_non_owner_cannot_update_event(self):
        """A different organizer should get 403 when trying to update another's event."""
        self.client.login(username='other_org', password='otherpass123')
        response = self.client.patch(
            reverse('event-api-detail', args=[self.event.pk]),
            data=json.dumps({'title': 'Hijacked Title'}),
            content_type='application/json',
        )
        assert response.status_code in (403, 404)

    def test_non_owner_cannot_delete_event(self):
        """A different organizer should get 403/404 when trying to delete another's event."""
        self.client.login(username='other_org', password='otherpass123')
        response = self.client.delete(
            reverse('event-api-detail', args=[self.event.pk]),
        )
        assert response.status_code in (403, 404)

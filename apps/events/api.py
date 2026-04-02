import logging

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, viewsets, permissions
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.exceptions import PermissionDenied
from django.core.signing import BadSignature, SignatureExpired
from django.core.cache import cache
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string

from django.conf import settings

from .models import Event, Ticket, CheckInLog
from .services import TicketSigner, generate_qr_image
from .serializers import ScanTicketSerializer, EventSerializer
from .sms import send_ticket_sms
from .tasks import send_webhook

logger = logging.getLogger(__name__)


class ScanTicketView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ScanTicketSerializer

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        token = serializer.validated_data['token']
        event_id = serializer.validated_data.get('event_id')
        gate_id = serializer.validated_data.get('gate_id', '')
        signer = TicketSigner()

        try:
            ticket_id = signer.unsign(token)
        except SignatureExpired:
            return Response({'error': 'Token expired'}, status=status.HTTP_403_FORBIDDEN)
        except BadSignature:
            return Response({'error': 'Invalid token signature'}, status=status.HTTP_403_FORBIDDEN)

        try:
            ticket = Ticket.objects.select_related('event', 'tier').get(id=ticket_id)
        except Ticket.DoesNotExist:
            return Response({'error': 'Ticket not found'}, status=status.HTTP_404_NOT_FOUND)

        # Scope validation: ensure ticket belongs to the expected event
        if event_id and str(ticket.event_id) != str(event_id):
            CheckInLog.objects.create(ticket=ticket, scanned_by=request.user, result='INVALID', gate_id=gate_id)
            return Response(
                {'error': 'Ticket does not belong to this event'},
                status=status.HTTP_403_FORBIDDEN
            )

        if ticket.status == 'ACTIVE':
            ticket.status = 'CHECKED_IN'
            ticket.save(update_fields=['status'])
            CheckInLog.objects.create(ticket=ticket, scanned_by=request.user, result='SUCCESS', gate_id=gate_id)
            # Fire webhook asynchronously
            send_webhook.delay(
                str(ticket.event.organizer_id),
                'ticket.checked_in',
                {
                    'ticket_id': str(ticket.id),
                    'attendee_name': ticket.attendee_name,
                    'attendee_email': ticket.attendee_email,
                    'tier': ticket.tier.name,
                    'event_id': str(ticket.event_id),
                    'gate_id': gate_id,
                },
            )
            return Response({
                'status': 'valid',
                'message': 'Check-in successful',
                'attendee_name': ticket.attendee_name,
                'attendee_email': ticket.attendee_email,
                'tier': ticket.tier.name,
                'event': ticket.event.title,
            }, status=status.HTTP_200_OK)

        elif ticket.status == 'CHECKED_IN':
            CheckInLog.objects.create(ticket=ticket, scanned_by=request.user, result='DUPLICATE', gate_id=gate_id)
            return Response({'status': 'duplicate', 'message': 'Already checked in'}, status=status.HTTP_409_CONFLICT)

        elif ticket.status == 'REVOKED':
            CheckInLog.objects.create(ticket=ticket, scanned_by=request.user, result='INVALID', gate_id=gate_id)
            return Response({'status': 'revoked', 'message': 'Ticket revoked'}, status=status.HTTP_403_FORBIDDEN)

        return Response({'error': 'Unknown ticket status'}, status=status.HTTP_400_BAD_REQUEST)


class EventViewSet(viewsets.ModelViewSet):
    """REST API for Events — scoped to the authenticated organizer's organizations."""
    serializer_class = EventSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Event.objects.filter(
            organizer__in=self.request.user.organizations.all()
        ).prefetch_related('tiers').order_by('-start_datetime')

    def perform_create(self, serializer):
        org = self.request.user.organizations.first()
        serializer.save(organizer=org)

    def perform_update(self, serializer):
        if serializer.instance.organizer not in self.request.user.organizations.all():
            raise PermissionDenied("You do not have permission to edit this event.")
        serializer.save()

    def perform_destroy(self, instance):
        if instance.organizer not in self.request.user.organizations.all():
            raise PermissionDenied("You do not have permission to delete this event.")
        instance.delete()


class MPesaCallbackView(APIView):
    """Receives M-Pesa STK Push payment result callback from Safaricom."""
    permission_classes = [AllowAny]

    def post(self, request):
        try:
            body = request.data.get('Body', {})
            stk_callback = body.get('stkCallback', {})
            result_code = stk_callback.get('ResultCode')
            checkout_request_id = stk_callback.get('CheckoutRequestID', '')

            if result_code == 0:
                # Look up the ticket ID stored by TicketPurchaseView after STK Push
                ticket_id = cache.get(f'mpesa_checkout_{checkout_request_id}')
                if ticket_id:
                    updated = Ticket.objects.filter(id=ticket_id, status='PENDING').update(status='ACTIVE')
                    if updated:
                        self._send_ticket_email(ticket_id)
                    cache.delete(f'mpesa_checkout_{checkout_request_id}')
                else:
                    logger.warning(f"MPesaCallback: no ticket found for CheckoutRequestID={checkout_request_id}")

            return Response({'ResultCode': 0, 'ResultDesc': 'Accepted'})
        except Exception as exc:
            logger.exception(f"MPesaCallback error: {exc}")
            return Response({'ResultCode': 1, 'ResultDesc': 'Error'})

    def _send_ticket_email(self, ticket_id):
        try:
            import base64
            ticket = Ticket.objects.select_related('event', 'tier', 'event__organizer').get(id=ticket_id)
            event = ticket.event
            org = event.organizer
            site_url = getattr(settings, 'SITE_URL', 'http://localhost:8000')
            verify_url = f"{site_url}/events/tickets/{ticket.unique_token}/verify/"

            qr_buf = generate_qr_image(ticket.unique_token)
            qr_b64 = base64.b64encode(qr_buf.getvalue()).decode()

            ctx = {
                'org_name': org.name,
                'org_logo_url': org.logo.url if org.logo else '',
                'primary_color': org.primary_color or '#0ea5e9',
                'attendee_name': ticket.attendee_name or 'there',
                'event_title': event.title,
                'event_date': event.start_datetime.strftime('%B %d, %Y at %H:%M'),
                'event_location': event.location,
                'tier_name': ticket.tier.name,
                'qr_b64': qr_b64,
                'verify_url': verify_url,
            }
            html_body = render_to_string('emails/ticket_confirmation.html', ctx)
            plain_body = (
                f"Hi {ticket.attendee_name or 'there'},\n\n"
                f"Your payment was confirmed! Ticket for {event.title}.\n"
                f"Date: {ctx['event_date']}\nLocation: {event.location}\nTier: {ticket.tier.name}\n\n"
                f"Verify at: {verify_url}\n\nThank you!"
            )
            subject = f"Your Ticket – {event.title}"
            email_msg = EmailMultiAlternatives(subject, plain_body, to=[ticket.attendee_email])
            email_msg.attach_alternative(html_body, 'text/html')
            qr_buf.seek(0)
            email_msg.attach(f"ticket_{ticket.id}.png", qr_buf.read(), 'image/png')
            email_msg.send()

            # Send SMS if phone is available
            if ticket.attendee_phone:
                send_ticket_sms(
                    phone=ticket.attendee_phone,
                    attendee_name=ticket.attendee_name,
                    event_title=event.title,
                    verify_url=verify_url,
                )
            # Fire webhook asynchronously
            send_webhook.delay(
                str(org.id),
                'ticket.activated',
                {
                    'ticket_id': str(ticket.id),
                    'attendee_name': ticket.attendee_name,
                    'attendee_email': ticket.attendee_email,
                    'tier': ticket.tier.name,
                    'event_id': str(event.id),
                    'event_title': event.title,
                },
            )
        except Exception as exc:
            logger.exception(f"Failed to send ticket email for ticket {ticket_id}: {exc}")

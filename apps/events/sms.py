import logging
from django.conf import settings

logger = logging.getLogger(__name__)


def send_ticket_sms(phone, attendee_name, event_title, verify_url):
    """
    Sends a ticket confirmation SMS via Africa's Talking.
    Silently logs and returns if AT_API_KEY is not configured (stub mode).
    """
    api_key = getattr(settings, 'AT_API_KEY', '')
    username = getattr(settings, 'AT_USERNAME', 'sandbox')
    sender_id = getattr(settings, 'AT_SENDER_ID', 'QRify')

    if not api_key:
        logger.info(
            f"[SMS STUB] Would send to {phone}: ticket for '{event_title}'. Verify: {verify_url}"
        )
        return

    try:
        import africastalking
        africastalking.initialize(username, api_key)
        sms = africastalking.SMS
        name_str = attendee_name or 'there'
        msg = (
            f"Hi {name_str}! Your {event_title} ticket is confirmed. "
            f"Verify at: {verify_url}"
        )
        # sender_id may be None for sandbox (AT ignores alphanumeric IDs in sandbox)
        response = sms.send(msg, [phone], sender_id=sender_id if sender_id else None)
        logger.info(f"SMS sent to {phone}: {response}")
    except ImportError:
        logger.warning("africastalking package not installed. SMS not sent.")
    except Exception as exc:
        logger.exception(f"Failed to send SMS to {phone}: {exc}")

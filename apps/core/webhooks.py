import json
import time
import hmac
import hashlib
import logging

import requests as http_requests

logger = logging.getLogger(__name__)


def dispatch_webhook(org, event_type, payload):
    """
    Fire webhook to all active org endpoints subscribed to event_type.
    Signed with HMAC-SHA256. Called synchronously — wrap in a Celery task.
    """
    from .models import WebhookEndpoint

    endpoints = WebhookEndpoint.objects.filter(organization=org, is_active=True)
    for endpoint in endpoints:
        if event_type not in (endpoint.events or []):
            continue
        body = json.dumps({
            'event': event_type,
            'data': payload,
            'ts': time.time(),
        }, default=str)
        sig = hmac.new(
            endpoint.secret.encode(),
            body.encode(),
            hashlib.sha256,
        ).hexdigest()
        try:
            http_requests.post(
                endpoint.url,
                data=body,
                timeout=10,
                headers={
                    'Content-Type': 'application/json',
                    'X-QRify-Signature': f'sha256={sig}',
                    'X-QRify-Event': event_type,
                },
            )
            logger.debug(f"Webhook delivered: {event_type} → {endpoint.url}")
        except Exception as exc:
            logger.warning(f"Webhook delivery failed [{event_type}] → {endpoint.url}: {exc}")

import base64
import logging
import requests
import segno
import io
from datetime import datetime
from django.conf import settings
from django.core.signing import Signer

logger = logging.getLogger(__name__)


class TicketSigner:
    """Handles cryptographic signing of ticket IDs to prevent forgery."""

    def __init__(self):
        self.signer = Signer()

    def sign(self, ticket_id):
        """Sign a ticket ID. Returns a string: 'ticket_id:signature'"""
        return self.signer.sign(str(ticket_id))

    def unsign(self, signed_value):
        """Verify and unsign. Returns the ticket_id if valid, raises BadSignature if not."""
        return self.signer.unsign(signed_value)


def generate_qr_image(data, scale=10):
    """Generates a QR code image from data. Returns a BytesIO PNG."""
    qrcode = segno.make_qr(data)
    out = io.BytesIO()
    qrcode.save(out, kind='png', scale=scale)
    out.seek(0)
    return out


class MPesaService:
    """
    Service for M-Pesa Daraja API STK Push.

    Required settings (configure via .env):
        MPESA_CONSUMER_KEY       - Daraja API consumer key
        MPESA_CONSUMER_SECRET    - Daraja API consumer secret
        MPESA_SHORTCODE          - Business short code (174379 for sandbox)
        MPESA_PASSKEY            - Lipa na M-Pesa online passkey
        MPESA_CALLBACK_URL       - Public URL for payment callbacks
        MPESA_ENV                - 'sandbox' or 'production' (default: sandbox)

    Without MPESA_PASSKEY the service runs in stub mode and logs to console.
    """

    SANDBOX_BASE = 'https://sandbox.safaricom.co.ke'
    PRODUCTION_BASE = 'https://api.safaricom.co.ke'

    @classmethod
    def _base_url(cls):
        env = getattr(settings, 'MPESA_ENV', 'sandbox')
        return cls.PRODUCTION_BASE if env == 'production' else cls.SANDBOX_BASE

    @classmethod
    def get_access_token(cls):
        """Obtain an OAuth access token from Safaricom."""
        consumer_key = getattr(settings, 'MPESA_CONSUMER_KEY', '')
        consumer_secret = getattr(settings, 'MPESA_CONSUMER_SECRET', '')

        if not consumer_key or not consumer_secret:
            return 'stub_token'

        credentials = base64.b64encode(f"{consumer_key}:{consumer_secret}".encode()).decode()
        url = f"{cls._base_url()}/oauth/v1/generate?grant_type=client_credentials"
        response = requests.get(
            url,
            headers={'Authorization': f'Basic {credentials}'},
            timeout=10,
        )
        response.raise_for_status()
        return response.json()['access_token']

    @classmethod
    def initiate_stk_push(cls, phone_number, amount, account_reference, transaction_desc):
        """
        Initiates an STK Push prompt on the user's phone.

        Args:
            phone_number: Kenyan number in format 2547XXXXXXXX
            amount: Integer KES amount
            account_reference: Short reference (max 12 chars)
            transaction_desc: Description shown on phone (max 13 chars)

        Returns:
            dict: Safaricom API response

        Raises:
            Exception: If API call fails
        """
        shortcode = getattr(settings, 'MPESA_SHORTCODE', '174379')
        passkey = getattr(settings, 'MPESA_PASSKEY', '')
        callback_url = getattr(settings, 'MPESA_CALLBACK_URL', 'https://example.com/api/mpesa/callback/')

        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')

        # Stub mode: no real credentials configured
        if not passkey:
            logger.info(
                f"[M-Pesa STUB] STK Push → {phone_number} | KES {amount} | Ref: {account_reference}"
            )
            return {
                'MerchantRequestID': 'stub-merchant-id',
                'CheckoutRequestID': 'stub-checkout-id',
                'ResponseCode': '0',
                'ResponseDescription': 'Success. Request accepted for processing (stub mode)',
                'CustomerMessage': 'Success. Request accepted for processing (stub mode)',
            }

        # Build Lipa na M-Pesa password: Base64(shortcode + passkey + timestamp)
        password = base64.b64encode(
            f"{shortcode}{passkey}{timestamp}".encode()
        ).decode()

        access_token = cls.get_access_token()
        url = f"{cls._base_url()}/mpesa/stkpush/v1/processrequest"

        payload = {
            'BusinessShortCode': shortcode,
            'Password': password,
            'Timestamp': timestamp,
            'TransactionType': 'CustomerPayBillOnline',
            'Amount': int(amount),
            'PartyA': phone_number,
            'PartyB': shortcode,
            'PhoneNumber': phone_number,
            'CallBackURL': callback_url,
            'AccountReference': str(account_reference)[:12],
            'TransactionDesc': str(transaction_desc)[:13],
        }

        response = requests.post(
            url,
            json=payload,
            headers={
                'Authorization': f'Bearer {access_token}',
                'Content-Type': 'application/json',
            },
            timeout=15,
        )
        response.raise_for_status()
        data = response.json()

        if data.get('ResponseCode') != '0':
            raise Exception(f"M-Pesa error: {data.get('ResponseDescription', 'Unknown error')}")

        logger.info(f"STK Push initiated for {phone_number}: CheckoutID={data.get('CheckoutRequestID')}")
        return data

import logging
import segno
from django.core.signing import Signer, BadSignature
from django.conf import settings
import io

logger = logging.getLogger(__name__)

class TicketSigner:
    """
    Handles cryptographic signing of ticket IDs to prevent forgery.
    """
    def __init__(self):
        self.signer = Signer()

    def sign(self, ticket_id):
        """
        Sign a ticket ID.
        Returns a string: 'ticket_id:signature'
        """
        return self.signer.sign(str(ticket_id))

    def unsign(self, signed_value):
        """
        Verify and unsign a ticket ID.
        Returns the ticket_id if valid, raises BadSignature if not.
        """
        return self.signer.unsign(signed_value)

def generate_qr_image(data, scale=10):
    """
    Generates a QR code image from data.
    Returns a BytesIO object containing the PNG image.
    """
    qrcode = segno.make_qr(data)
    out = io.BytesIO()
    qrcode.save(out, kind='png', scale=scale)
    out.seek(0)
    return out

class MPesaService:
    """
    Service to handle M-Pesa transactions.
    Currently stubbed for testing.
    """
    
    @staticmethod
    def initiate_stk_push(phone_number, amount, account_reference, transaction_desc):
        """
        Initiates an STK Push prompt to the user's phone.
        """
        logger.info(f"Initiating STK Push to {phone_number} for {amount} -> {account_reference}")
        
        # In a real implementation:
        # 1. Get Access Token (Auth)
        # 2. POST to /mpesa/stkpush/v1/processrequest
        
        # Stub response
        return {
            "MerchantRequestID": "29115-34620561-1",
            "CheckoutRequestID": "ws_CO_191220191020363925",
            "ResponseCode": "0",
            "ResponseDescription": "Success. Request accepted for processing",
            "CustomerMessage": "Success. Request accepted for processing"
        }

def create_payment_intent(amount, currency='usd'):
    """
    Stub for Stripe payment intent creation.
    Requires STRIPE_API_KEY in settings.
    """
    # import stripe
    # stripe.api_key = settings.STRIPE_API_KEY
    # intent = stripe.PaymentIntent.create(...)
    
    return {
        'id': 'pi_stub_123456789',
        'client_secret': 'pi_stub_secret_123'
    }

def confirm_payment(payment_intent_id):
    """
    Stub for confirming payment.
    """
    return True

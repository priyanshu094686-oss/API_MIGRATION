"""Application entry helper importing payment_service."""

from services.payment_service import CheckoutService


def run_checkout(card: str, amount: float) -> dict:
    svc = CheckoutService()
    return svc.process_order(token=card, total_amount=amount)

"""Pytest suite for the PayFlow demo application."""

from checkout_runner import run_checkout
from services.payment_service import CheckoutService


def test_checkout_returns_reference_and_status():
    result = run_checkout("tok_visa_4242", 49.99)
    assert "reference" in result
    assert result["reference"].startswith("tx_")
    assert result["status"] in ("OK", "SUCCEEDED")


def test_checkout_service_direct():
    svc = CheckoutService(api_key="test_123")
    res = svc.process_order(token="tok_mc_9999", total_amount=19.50)
    assert res["reference"].startswith("tx_")
    assert res["status"] in ("OK", "SUCCEEDED")

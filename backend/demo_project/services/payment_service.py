"""Order checkout service using PayFlow SDK v1.0 APIs."""

from payflow_sdk import PayFlowClient


class CheckoutService:
    def __init__(self, api_key: str = "demo_key"):
        self.client = PayFlowClient(api_key=api_key)

    def process_order(self, token: str, total_amount: float) -> dict:
        response = self.client.charge_card(
            card_token=token,
            amount_usd=total_amount,
        )
        tx_ref = response["tx_id"]
        status = self.client.get_tx_status(tx_id=tx_ref)
        return {
            "reference": tx_ref,
            "status": status,
        }

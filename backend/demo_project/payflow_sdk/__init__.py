"""PayFlow SDK (supports v1.0 legacy methods and v2.0 methods for migration demo)."""

from typing import Any, Dict


class PayFlowClient:
    """Simulated payment gateway client demonstrating v1.0 -> v2.0 breaking changes."""

    def __init__(self, api_key: str):
        self.api_key = api_key
        self._transactions: Dict[str, Dict[str, Any]] = {}

    # --- v1.0 Deprecated APIs ---
    def charge_card(self, card_token: str, amount_usd: float) -> Dict[str, Any]:
        tx_id = f"tx_{len(self._transactions) + 1001}"
        record = {
            "tx_id": tx_id,
            "status_code": "OK",
            "amount_usd": amount_usd,
            "token": card_token,
        }
        self._transactions[tx_id] = record
        return record

    def get_tx_status(self, tx_id: str) -> str:
        tx = self._transactions.get(tx_id)
        return tx["status_code"] if tx else "NOT_FOUND"

    # --- v2.0 New APIs ---
    def create_payment(self, payment_token: str, amount_cents: float) -> Dict[str, Any]:
        transaction_id = f"tx_{len(self._transactions) + 2001}"
        record = {
            "transaction_id": transaction_id,
            "status": "SUCCEEDED",
            "amount_cents": amount_cents,
            "token": payment_token,
        }
        self._transactions[transaction_id] = record
        return record

    def fetch_payment_status(self, transaction_id: str) -> str:
        tx = self._transactions.get(transaction_id)
        return tx["status"] if tx else "NOT_FOUND"

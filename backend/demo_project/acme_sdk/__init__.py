"""Acme SDK supporting v1 and v2 behaviors for migration demonstration."""

from typing import Any, Dict, Tuple


class AcmeClient:
    """AcmeClient v1 (deprecated methods) and v2 (updated methods)."""

    def __init__(self, api_key: str = "acme_demo_key"):
        self.api_key = api_key
        self._users: Dict[str, str] = {
            "u_101": "alice@acme.io",
            "u_102": "bob@acme.io",
        }

    # --- v1 API ---
    def fetch_user(self, user_id: str) -> Dict[str, Any]:
        email = self._users.get(user_id, "unknown@acme.io")
        return {"id": user_id, "email": email}

    def get_user(self, user_id: str) -> Tuple[str, str]:
        """In v1, get_user returned a (user_id, email) tuple. In v2, it returns a dict."""
        email = self._users.get(user_id, "unknown@acme.io")
        return (user_id, email)

    def create_profile(self, name: str = "", user_name: str = "") -> Dict[str, str]:
        resolved = user_name or name
        return {"user_name": resolved, "status": "created"}


class AcmeClientV2(AcmeClient):
    """AcmeClient v2 where get_user returns a dict instead of a tuple."""

    def get_user(self, user_id: str) -> Dict[str, str]:  # type: ignore[override]
        email = self._users.get(user_id, "unknown@acme.io")
        return {"id": user_id, "email": email}

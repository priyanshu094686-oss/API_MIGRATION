"""Sample application module using Acme SDK v1 patterns (exactly 4 deprecated usages)."""

from acme_sdk import AcmeClient
from acme_sdk.utils import parse


def normalize_handle(raw: str) -> str:
    return parse(raw)


def lookup_user(client: AcmeClient, user_id: str) -> dict:
    return client.fetch_user(user_id)


def register_user(client: AcmeClient, raw_name: str) -> dict:
    clean = normalize_handle(raw_name)
    return client.create_profile(name=clean)


def unpack_user_email(client: AcmeClient, user_id: str) -> str:
    uid, email = client.get_user(user_id)
    return f"{uid}:{email}"

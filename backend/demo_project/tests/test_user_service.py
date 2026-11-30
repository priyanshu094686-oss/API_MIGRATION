"""8 pytest tests for the acme_sdk demo application."""

from acme_sdk import AcmeClient
from user_service import lookup_user, normalize_handle, register_user, unpack_user_email


def test_normalize_handle_strips_whitespace():
    assert normalize_handle("  Alice  ") == "alice"


def test_normalize_handle_empty():
    assert normalize_handle("   ") == ""


def test_lookup_user_known_id():
    client = AcmeClient()
    res = lookup_user(client, "u_101")
    assert res["id"] == "u_101"
    assert res["email"] == "alice@acme.io"


def test_lookup_user_unknown_id():
    client = AcmeClient()
    res = lookup_user(client, "u_999")
    assert res["email"] == "unknown@acme.io"


def test_register_user_creates_profile():
    client = AcmeClient()
    res = register_user(client, "  Bob  ")
    assert res["user_name"] == "bob"
    assert res["status"] == "created"


def test_register_user_preserves_status():
    client = AcmeClient()
    res = register_user(client, "charlie")
    assert res["status"] == "created"


def test_unpack_user_email_known():
    client = AcmeClient()
    assert unpack_user_email(client, "u_101") == "u_101:alice@acme.io"


def test_unpack_user_email_bob():
    client = AcmeClient()
    assert unpack_user_email(client, "u_102") == "u_102:bob@acme.io"

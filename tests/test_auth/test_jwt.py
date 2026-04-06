import uuid

import jwt.exceptions
import pytest

from agentforge.auth.jwt import create_access_token, verify_token


def test_create_and_verify_token():
    user_id = uuid.uuid4()
    token = create_access_token(user_id, "admin")

    payload = verify_token(token)
    assert payload.sub == str(user_id)
    assert payload.role == "admin"
    assert payload.tenant_id is None


def test_token_with_tenant():
    user_id = uuid.uuid4()
    tenant_id = uuid.uuid4()
    token = create_access_token(user_id, "lead", tenant_id)

    payload = verify_token(token)
    assert payload.tenant_id == str(tenant_id)


def test_invalid_token():
    with pytest.raises(jwt.exceptions.DecodeError):
        verify_token("invalid.token.here")


def test_different_roles():
    for role in ("admin", "lead", "viewer"):
        uid = uuid.uuid4()
        token = create_access_token(uid, role)
        payload = verify_token(token)
        assert payload.role == role

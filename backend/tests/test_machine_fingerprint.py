"""Fingerprint della macchina (machine_id.py) e GET /api/system/fingerprint."""
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.routers.fingerprint_router import router
from backend.services import machine_id

SECRET = "test-only-fingerprint-secret-with-enough-length-0123456789"


def _token(**overrides) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": "portal", "token_type": "service", "scope": "fingerprint", "iss": "pramaia-portal",
               "iat": now, "exp": now + timedelta(minutes=2)}
    payload.update(overrides)
    return jwt.encode(payload, SECRET, algorithm="HS256")


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("PRAMAIA_JWT_SECRET", SECRET)
    monkeypatch.delenv("PRAMAIA_JWT_REQUIRE_RS256", raising=False)
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def _get(client, token=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return client.get("/api/system/fingerprint", headers=headers)


def test_without_token_401(client):
    assert _get(client).status_code == 401
    assert _get(client, "non-un-jwt").status_code == 401


def test_expired_token_401(client):
    now = datetime.now(timezone.utc)
    assert _get(client, _token(iat=now - timedelta(minutes=5), exp=now - timedelta(minutes=3))).status_code == 401


def test_user_token_403(client):
    assert _get(client, _token(sub="utente-1", token_type="access")).status_code == 403


def test_portal_token_gets_the_fingerprint(client):
    response = _get(client, _token())
    assert response.status_code == 200
    data = response.json()
    assert data["fingerprint"] == machine_id.machine_fingerprint()
    assert len(data["fingerprint"]) == 64
    assert data["generated_at"]
    assert {"platform", "machine", "processor", "python_version", "mac_address_hash", "fingerprint_source"} <= set(data["info"])


def _smbios(version, uuid_bytes):
    """Tabella SMBIOS minima: una struttura di tipo 1 (sistema) e la fine tabella."""
    t1 = bytes([1, 0x1B, 0, 0]) + bytes(4) + uuid_bytes + bytes(3) + b"\0\0"
    end = bytes([127, 4, 1, 0]) + b"\0\0"
    data = t1 + end
    return bytes([0, version[0], version[1], 0]) + len(data).to_bytes(4, "little") + data


def test_smbios_uuid_parsing():
    u = uuid.UUID("1c298f44-4e69-11f1-83c2-bcd22c062696")
    assert machine_id._parse_smbios_uuid(_smbios((3, 8), u.bytes_le)) == str(u)
    assert machine_id._parse_smbios_uuid(_smbios((2, 4), u.bytes)) == str(u)
    # UUID finti dei firmware: si passa alla fonte successiva
    assert machine_id._parse_smbios_uuid(_smbios((3, 8), bytes(16))) is None
    assert machine_id._parse_smbios_uuid(_smbios((3, 8), b"\xff" * 16)) is None
    assert machine_id._parse_smbios_uuid(b"") is None


def test_fingerprint_follows_the_board_not_name_or_network(monkeypatch):
    machine_id.machine_identity.cache_clear()
    monkeypatch.setattr(machine_id, "machine_identity", lambda: ("smbios_uuid", "1c298f44-4e69-11f1-83c2-bcd22c062696"))
    before = machine_id.machine_fingerprint()
    monkeypatch.setattr(machine_id.platform, "node", lambda: "server-rinominato")
    monkeypatch.setattr(machine_id.uuid, "getnode", lambda: 0x0A0B0C0D0E0F)
    assert machine_id.machine_fingerprint() == before
    monkeypatch.setattr(machine_id, "machine_identity", lambda: ("smbios_uuid", "aaaaaaaa-4e69-11f1-83c2-bcd22c062696"))
    assert machine_id.machine_fingerprint() != before


def test_licenses_with_the_old_fingerprint_still_match():
    assert machine_id.fingerprint_matches(machine_id.machine_fingerprint())
    assert machine_id.fingerprint_matches(machine_id.legacy_fingerprint())
    assert machine_id.fingerprint_matches(machine_id.machine_fingerprint().upper())
    assert not machine_id.fingerprint_matches("0" * 64)
    assert not machine_id.fingerprint_matches("")


def test_this_machine_has_a_real_identity():
    machine_id.machine_identity.cache_clear()
    source, value = machine_id.machine_identity()
    if machine_id.platform.system() in ("Windows", "Linux"):
        assert source in ("smbios_uuid", "os_install_id")
        assert value

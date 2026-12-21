"""App Admin vale solo per questa app: chi è admin di un'altra app qui è un utente normale."""
import pytest
from fastapi import HTTPException

from backend.auth.permissions import is_app_admin, require_app_admin
from backend.auth.portal_jwt import TokenPayload

APP_ID = "PramaIA-PrivacyManager"
OTHER_APP = "pramaia-altra-app"


def _user(**claims) -> TokenPayload:
    return TokenPayload({"sub": "u1", "email": "u1@example.org", "roles": [], "tenant_id": "tenant-a",
                         "tenant_role": "member", **claims})


@pytest.fixture(autouse=True)
def _app_id(monkeypatch):
    monkeypatch.setenv("APP_ID", APP_ID)


def test_is_app_admin_without_app_id_means_this_app():
    assert is_app_admin(_user(app_admin_for=[APP_ID]))
    assert is_app_admin(_user(app_admin_for=[OTHER_APP, APP_ID]))
    assert is_app_admin(_user(tenant_role="global_admin"))
    assert not is_app_admin(_user(app_admin_for=[OTHER_APP]))
    assert not is_app_admin(_user(app_admin_for=[]))
    assert is_app_admin(_user(app_admin_for=[OTHER_APP]), OTHER_APP)


def test_require_app_admin_rejects_the_admin_of_another_app():
    check = require_app_admin()
    admin = _user(app_admin_for=[APP_ID])
    assert check(user_data=admin) is admin
    with pytest.raises(HTTPException) as error:
        check(user_data=_user(app_admin_for=[OTHER_APP]))
    assert error.value.status_code == 403

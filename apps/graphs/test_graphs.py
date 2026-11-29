"""pytest (no browser) tests for the graphs app: JWT→exchange-code bridge, session access to
/graphs/ and the data endpoints, and per-role scoping.

Run (needs pytest + pytest-django): ``pytest apps/graphs/test_graphs.py --ds=djangoproject.settings``
Relies on the seed users (admin / doctor / paciente) of reciplus-common's `seed_users`; tests
skip when they are missing. Runs inside pytest-django's per-test transaction, so the sessions
and last_login rows created by `login()` are rolled back.
"""
import time

import pytest
from django.conf import settings
from django.test import Client
from jose import jwt

from apps.graphs import consts as graphs_consts
from apps.graphs.auth_bridge import (
    AuthBridgeError, create_exchange_code, redeem_exchange_code, resolve_user_from_token,
)
from user.models import User

pytestmark = pytest.mark.django_db


def _user(username: str) -> User:
    user = User.objects.filter(username=username, is_active=True).first()
    if user is None:
        pytest.skip(f"seed user '{username}' not found")
    return user


def _token(user: User, token_type: str = "access", exp_in: int = 600, secret: str | None = None) -> str:
    payload = {"token_type": token_type, "user_id": user.id, "exp": int(time.time()) + exp_in}
    return jwt.encode(payload, secret or settings.SECRET_KEY, algorithm="HS256")


def _logged_in_client(username: str) -> Client:
    client = Client()
    client.force_login(_user(username), backend="django.contrib.auth.backends.ModelBackend")
    return client


# ── Bridge: token validation (unit) ───────────────────────────────────────────


def test_valid_doctor_token_resolves_the_user():
    doctor = _user("doctor")
    assert resolve_user_from_token(_token(doctor)).id == doctor.id


@pytest.mark.parametrize("make", [
    lambda u: "garbage",
    lambda u: _token(u, token_type="refresh"),
    lambda u: _token(u, exp_in=-60),
    lambda u: _token(u, secret="another-secret"),
])
def test_invalid_tokens_are_rejected(make):
    with pytest.raises(AuthBridgeError):
        resolve_user_from_token(make(_user("doctor")))


def test_token_for_user_outside_allowed_groups_is_forbidden():
    with pytest.raises(AuthBridgeError):
        resolve_user_from_token(_token(_user("paciente")))


def test_token_for_unknown_user_is_rejected():
    ghost = User(id=99999999, username="ghost")
    with pytest.raises(AuthBridgeError):
        resolve_user_from_token(_token(ghost))


# ── Bridge: exchange codes ─────────────────────────────────────────────────────


def test_exchange_code_is_single_use():
    doctor = _user("doctor")
    code = create_exchange_code(doctor)
    assert redeem_exchange_code(code).id == doctor.id
    assert redeem_exchange_code(code) is None


def test_unknown_exchange_code_redeems_to_none():
    assert redeem_exchange_code("does-not-exist") is None


def test_exchange_codes_are_unique_and_opaque():
    doctor = _user("doctor")
    a, b = create_exchange_code(doctor), create_exchange_code(doctor)
    assert a != b and len(a) >= 24 and "doctor" not in a


# ── POST /graphs/api/exchange-code ─────────────────────────────────────────────


def _exchange(authorization: str | None):
    headers = {"HTTP_AUTHORIZATION": authorization} if authorization else {}
    return Client().post("/graphs/api/exchange-code", **headers)


def test_exchange_code_endpoint_without_header_is_401():
    assert _exchange(None).status_code == 401


@pytest.mark.parametrize("header", ["Bearer ", "Bearer", "Basic abc", "Bearer garbage"])
def test_exchange_code_endpoint_with_bad_header_is_401(header):
    assert _exchange(header).status_code == 401


def test_exchange_code_endpoint_rejects_refresh_token():
    assert _exchange(f"Bearer {_token(_user('doctor'), token_type='refresh')}").status_code == 401


def test_exchange_code_endpoint_rejects_patient():
    assert _exchange(f"Bearer {_token(_user('paciente'))}").status_code == 401


def test_exchange_code_endpoint_gives_a_code_to_doctor_and_admin():
    for username in ("doctor", "admin"):
        r = _exchange(f"Bearer {_token(_user(username))}")
        assert r.status_code == 200 and r.json()["code"]


# ── GET /graphs/ (page) ────────────────────────────────────────────────────────


def test_page_without_session_is_403():
    assert Client().get("/graphs/").status_code == 403


def test_page_with_invalid_code_is_403():
    assert Client().get("/graphs/?code=bogus").status_code == 403


def test_page_with_code_logs_in_and_redirects_then_serves():
    client = Client()
    code = create_exchange_code(_user("doctor"))
    r = client.get(f"/graphs/?code={code}")
    assert r.status_code == 302 and "code=" not in r["Location"]
    assert client.get("/graphs/").status_code == 200
    assert Client().get(f"/graphs/?code={code}").status_code == 403  # already consumed


def test_page_forbidden_for_patient_session():
    assert _logged_in_client("paciente").get("/graphs/").status_code == 403


def test_page_ok_for_doctor_and_admin_sessions():
    for username in ("doctor", "admin"):
        assert _logged_in_client(username).get("/graphs/").status_code == 200


# ── Data endpoints ────────────────────────────────────────────────────────────

DATA_PATHS = ["/graphs/api/summary", "/graphs/api/profits-and-losses"]


@pytest.mark.parametrize("path", DATA_PATHS)
def test_data_endpoints_require_a_session(path):
    assert Client().get(path).status_code == 401


@pytest.mark.parametrize("path", DATA_PATHS)
def test_data_endpoints_forbidden_for_patient(path):
    assert _logged_in_client("paciente").get(path).status_code == 401


@pytest.mark.parametrize("path", DATA_PATHS)
@pytest.mark.parametrize("username", ["doctor", "admin"])
def test_data_endpoints_ok_for_allowed_roles(path, username):
    r = _logged_in_client(username).get(path)
    assert r.status_code == 200
    assert isinstance(r.json(), dict)


def test_profits_and_losses_has_aligned_series():
    data = _logged_in_client("admin").get("/graphs/api/profits-and-losses").json()
    series = [v for v in data.values() if isinstance(v, list)]
    assert series and len({len(s) for s in series}) == 1
    assert len(series[0]) >= graphs_consts.MONTHS_BACK


def test_profits_and_losses_accepts_a_date_range():
    r = _logged_in_client("admin").get("/graphs/api/profits-and-losses?date_from=2026-01-01&date_to=2026-03-31")
    assert r.status_code == 200


@pytest.mark.parametrize("path", DATA_PATHS)
@pytest.mark.parametrize("params", [
    "date_from=not-a-date", "date_to=2026-13-45", "date_from=%27%3B--",  # malformed
    "date_from=2026-12-31&date_to=2026-01-01",  # inverted range
])
def test_bad_dates_are_a_422_not_a_500(path, params):
    r = _logged_in_client("admin").get(f"{path}?{params}")
    assert r.status_code == 422, f"{path}?{params} -> {r.status_code}"

from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from frontend import auth
from frontend.auth import authenticated_username


@pytest.mark.parametrize(
    ("headers", "expected"),
    [
        ({"X-Authenticated-User": "pilot01"}, "pilot01"),
        ({"X-Authenticated-User": "Cielo.user-2"}, "Cielo.user-2"),
        ({}, None),
        ({"X-Authenticated-User": ""}, None),
        ({"X-Authenticated-User": "bad user"}, None),
        ({"X-Authenticated-User": "x" * 65}, None),
        ({"X-Authenticated-User": "user\r\nX-Admin: true"}, None),
    ],
)
def test_proxy_username_must_be_present_and_well_formed(headers, expected):
    assert authenticated_username(headers) == expected


def test_login_gate_stops_without_a_proxy_identity(monkeypatch):
    class LoginGateStopped(Exception):
        pass

    def stop_login_gate():
        raise LoginGateStopped()

    monkeypatch.setattr(
        auth.st,
        "context",
        SimpleNamespace(headers={}),
    )
    monkeypatch.setattr(auth.st, "container", lambda **_: nullcontext())
    monkeypatch.setattr(auth.st, "title", lambda _: None)
    monkeypatch.setattr(auth.st, "info", lambda _: None)
    monkeypatch.setattr(auth.st, "stop", stop_login_gate)

    with pytest.raises(LoginGateStopped):
        auth.require_proxy_login()


def test_proxy_identity_is_returned_for_a_valid_session(monkeypatch):
    monkeypatch.setattr(
        auth.st,
        "context",
        SimpleNamespace(headers={"X-Authenticated-User": "pilot01"}),
    )

    assert auth.require_proxy_login() == "pilot01"

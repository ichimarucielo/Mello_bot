import pytest


@pytest.fixture(autouse=True)
def bypass_proxy_auth_for_streamlit_app_tests(request, monkeypatch):
    test_source = request.path.read_text(encoding="utf-8")
    if "AppTest" in test_source:
        # UI tests cover page behavior; proxy authentication has dedicated unit tests.
        monkeypatch.setattr("frontend.auth.require_proxy_login", lambda: "pilot01")

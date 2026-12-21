"""Tests for reading sporet.no's login pages."""

import base64
import hashlib
from pathlib import Path

import pytest

from custom_components.sporet.login import (
    CODE_FIELD,
    IDENTIFIER_FIELD,
    LoginError,
    LoginPageChanged,
    code_from_callback,
    error_message,
    find_form_with,
    pkce_pair,
)

FIXTURES = Path(__file__).parent / "fixtures"


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text()


def test_login_page_identifier_form_is_found_not_the_vipps_one():
    form = find_form_with(fixture("login.html"), IDENTIFIER_FIELD)

    assert form.form_id == "account"
    assert form.fields[IDENTIFIER_FIELD] == ""
    assert form.fields["__RequestVerificationToken"] == "ANTIFORGERY-TOKEN"
    assert form.fields["ReturnUrl"].startswith("/connect/authorize?client_id=geodata-public")


def test_code_page_form_keeps_the_hidden_fields():
    form = find_form_with(fixture("code_page.html"), CODE_FIELD)

    assert form.action is None
    assert form.fields == {
        "Identifier": "+4799999999",
        "ReturnUrl": "/connect/authorize?client_id=geodata-public",
        "OtpCode": "",
        "__RequestVerificationToken": "ANTIFORGERY-TOKEN",
    }


def test_missing_form_means_the_page_changed():
    with pytest.raises(LoginPageChanged):
        find_form_with(fixture("login.html"), CODE_FIELD)


def test_error_message_from_a_rejected_login():
    assert error_message(fixture("login_rejected.html")) == "Vi kunne ikke logge deg inn"


def test_no_error_message_on_a_fresh_login_page():
    assert error_message(fixture("login.html")) is None


def test_pkce_challenge_is_the_s256_of_the_verifier():
    verifier, challenge = pkce_pair()

    digest = hashlib.sha256(verifier.encode()).digest()
    assert challenge == base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    assert 43 <= len(verifier) <= 128


def test_code_from_callback():
    location = "https://www.sporet.no/callback?code=abc-123&state=x&iss=https%3A%2F%2Flogin.sporet.no%2F"

    assert code_from_callback(location) == "abc-123"


def test_callback_with_an_error_is_refused():
    with pytest.raises(LoginError, match="access_denied"):
        code_from_callback("https://www.sporet.no/callback?error=access_denied")


def test_callback_without_a_code_means_the_page_changed():
    with pytest.raises(LoginPageChanged):
        code_from_callback("https://www.sporet.no/callback?state=x")

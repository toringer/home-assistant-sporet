"""Log in to sporet.no with a one-time code, the way the web app does.

login.sporet.no only lets its public client redirect back to sporet.no's own
callback, so Home Assistant cannot receive a normal OAuth redirect. Instead
this fills in the same two forms a browser would (mobile number or e-mail,
then the code from the SMS) and stops at the redirect to the callback, where
it picks up the authorization code and exchanges it for tokens itself. PKCE
binds that code to a verifier only this login knows.
"""

import base64
import hashlib
import logging
import secrets
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import parse_qs, urljoin, urlparse

import aiohttp

from .const import (
    OIDC_AUTHORIZE_URL,
    OIDC_CLIENT_ID,
    OIDC_REDIRECT_URI,
    OIDC_SCOPE,
    OIDC_TOKEN_URL,
    USER_AGENT,
)

_LOGGER = logging.getLogger(__name__)

IDENTIFIER_FIELD = "Input.Identifier"
CODE_FIELD = "OtpCode"
MAX_REDIRECTS = 10


class LoginError(Exception):
    """The login could not be completed."""


class LoginRejected(LoginError):
    """Sporet answered the form with an error, e.g. an unknown number or a wrong code."""


class LoginPageChanged(LoginError):
    """The login pages no longer look the way this module expects."""


@dataclass
class Form:
    """An HTML form: where it posts to and the fields it would send."""

    form_id: str | None
    action: str | None
    fields: dict[str, str] = field(default_factory=dict)


class _FormParser(HTMLParser):
    """Collect every form, and the text of the page's validation summary."""

    def __init__(self) -> None:
        super().__init__()
        self.forms: list[Form] = []
        self.errors: list[str] = []
        self._in_error_summary = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "form":
            self.forms.append(Form(attributes.get("id"), attributes.get("action")))
        elif tag == "input" and self.forms and attributes.get("name"):
            self.forms[-1].fields[attributes["name"]] = attributes.get("value") or ""
        elif "validation-summary-errors" in (attributes.get("class") or ""):
            self._in_error_summary = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "div":
            self._in_error_summary = False

    def handle_data(self, data: str) -> None:
        if self._in_error_summary and data.strip():
            self.errors.append(data.strip())


def parse_page(html: str) -> _FormParser:
    """Parse a login page into its forms and error messages."""
    parser = _FormParser()
    parser.feed(html)
    return parser


def find_form_with(html: str, field_name: str) -> Form:
    """Return the form that has the given input field."""
    for form in parse_page(html).forms:
        if field_name in form.fields:
            return form
    raise LoginPageChanged(f"No form with a {field_name} field")


def error_message(html: str) -> str | None:
    """Return the error Sporet shows above the form, if any."""
    errors = parse_page(html).errors
    if errors:
        return " ".join(errors)
    return None


def pkce_pair() -> tuple[str, str]:
    """Return a PKCE code verifier and its S256 challenge."""
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode()).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    return verifier, challenge


def code_from_callback(location: str) -> str:
    """Return the authorization code from the redirect to the callback."""
    query = parse_qs(urlparse(location).query)
    if "error" in query:
        raise LoginError(f"Sporet refused the login: {query['error'][0]}")
    if "code" not in query:
        raise LoginPageChanged("The callback carried no authorization code")
    return query["code"][0]


class SporetLogin:
    """One login, from mobile number or e-mail to a set of tokens.

    The session must keep cookies between the two steps: the code form is
    only valid together with the cookies set when the number was submitted.
    """

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session
        self._verifier, self._challenge = pkce_pair()
        self._code_form: Form | None = None
        self._code_page_url: str | None = None

    async def async_request_code(self, identifier: str) -> None:
        """Submit the mobile number or e-mail, which makes Sporet send a code."""
        login_page_url, login_html = await self._async_get_page(
            OIDC_AUTHORIZE_URL,
            params={
                "client_id": OIDC_CLIENT_ID,
                "redirect_uri": OIDC_REDIRECT_URI,
                "response_type": "code",
                "scope": OIDC_SCOPE,
                "code_challenge": self._challenge,
                "code_challenge_method": "S256",
            },
        )
        form = find_form_with(login_html, IDENTIFIER_FIELD)
        response_url, status, location, html = await self._async_post_form(
            login_page_url, form, {IDENTIFIER_FIELD: identifier}
        )
        if location is None:
            raise LoginRejected(error_message(html) or f"HTTP {status}")

        # The code page is kept from here on: loading it again might send
        # another SMS and make the first code useless.
        self._code_page_url, code_html = await self._async_get_page(
            urljoin(response_url, location)
        )
        self._code_form = find_form_with(code_html, CODE_FIELD)

    async def async_submit_code(self, code: str) -> dict[str, str]:
        """Submit the one-time code and return the tokens it was exchanged for."""
        if self._code_form is None or self._code_page_url is None:
            raise LoginError("No code has been requested yet")

        response_url, status, location, html = await self._async_post_form(
            self._code_page_url, self._code_form, {CODE_FIELD: code.strip()}
        )
        if location is None:
            # A wrong code brings the page back with a fresh form to try again.
            for form in parse_page(html).forms:
                if CODE_FIELD in form.fields:
                    self._code_form = form
            raise LoginRejected(error_message(html) or f"HTTP {status}")

        callback = await self._async_follow_to_callback(urljoin(response_url, location))
        return await self._async_exchange_code(code_from_callback(callback))

    async def _async_get_page(
        self, url: str, params: dict[str, str] | None = None
    ) -> tuple[str, str]:
        """GET a page, following redirects, and return its final URL and HTML."""
        async with self._session.get(
            url, params=params, headers={"User-Agent": USER_AGENT}
        ) as response:
            response.raise_for_status()
            return str(response.url), await response.text()

    async def _async_post_form(
        self, page_url: str, form: Form, values: dict[str, str]
    ) -> tuple[str, int, str | None, str]:
        """Post a form without following redirects.

        Returns the response URL, status, redirect target (None if the page
        answered with HTML instead) and body.
        """
        data = {**form.fields, **values}
        action = urljoin(page_url, form.action or page_url)
        async with self._session.post(
            action,
            data=data,
            headers={"User-Agent": USER_AGENT},
            allow_redirects=False,
        ) as response:
            if response.status in (301, 302, 303, 307, 308):
                return str(response.url), response.status, response.headers["Location"], ""
            response.raise_for_status()
            return str(response.url), response.status, None, await response.text()

    async def _async_follow_to_callback(self, url: str) -> str:
        """Follow redirects by hand and return the one that points at the callback.

        Following it would hand the code to sporet.no's web app instead.
        """
        for _ in range(MAX_REDIRECTS):
            if url.startswith(OIDC_REDIRECT_URI):
                return url
            async with self._session.get(
                url, headers={"User-Agent": USER_AGENT}, allow_redirects=False
            ) as response:
                location = response.headers.get("Location")
                if location is None:
                    raise LoginPageChanged(
                        f"Expected a redirect from {response.url}, got HTTP {response.status}"
                    )
                url = urljoin(str(response.url), location)
        raise LoginPageChanged("Too many redirects before the callback")

    async def _async_exchange_code(self, code: str) -> dict[str, str]:
        """Exchange the authorization code for tokens."""
        async with self._session.post(
            OIDC_TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "client_id": OIDC_CLIENT_ID,
                "code": code,
                "redirect_uri": OIDC_REDIRECT_URI,
                "code_verifier": self._verifier,
            },
            headers={"User-Agent": USER_AGENT},
        ) as response:
            body = await response.json()
            if response.status != 200 or "access_token" not in body:
                raise LoginError(
                    f"Token exchange failed: {body.get('error_description', response.status)}"
                )
        _LOGGER.debug("Signed in to Sporet with a one-time code")
        return body

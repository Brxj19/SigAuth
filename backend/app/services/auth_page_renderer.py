"""HTML renderers for branded authorization and auth-adjacent pages (HP-01 through HP-08).

Migrated from Python string builders to Jinja2 templates.

Security invariants (SEC-01, SEC-02, SEC-06):
- Zero inline <script> tags and zero external CDN scripts (strict CSP `script-src 'self'`).
- All hosted POST forms embed a flow-bound CSRF token and server-generated `tx` ID.
- Jinja2 autoescaping enabled globally for *.html templates.
- `_safe_logo_url` and `_safe_redirect_url` sanitize URLs before passing to templates.
- `client_logo_url` is strictly validated to `https://` (or `http://` in development).
"""

from __future__ import annotations

import os
from typing import Optional
from urllib.parse import quote, urlparse

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.branding import PRODUCT_NAME, PRODUCT_TAGLINE
from app.config import settings

SCOPE_LABELS: dict[str, tuple[str, str]] = {
    "openid": ("Identity verification", "Confirm who you are and complete secure sign-in."),
    "profile": ("Basic profile", "See your name and standard profile details."),
    "email": ("Email address", "Read the email address linked to your account."),
    "offline_access": (
        "Persistent access",
        "Keep access active without asking you to sign in every time.",
    ),
}

_DANGEROUS_URI_SCHEMES = frozenset({"javascript", "data", "vbscript", "file", "blob"})

_TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "templates")

_jinja_env = Environment(
    loader=FileSystemLoader(_TEMPLATE_DIR),
    autoescape=select_autoescape(["html"]),
    trim_blocks=True,
    lstrip_blocks=True,
)


def _format_html(value: str, **kwargs: str) -> str:
    """Simple string format that works inside autoescaped templates."""
    from markupsafe import Markup

    safe_kwargs = {k: Markup(f"<strong>{Markup.escape(v)}</strong>") for k, v in kwargs.items()}
    return Markup(value).format(**safe_kwargs)


_jinja_env.filters["format_html"] = _format_html


# ── HP-08: i18n-ready string registry ──────────────────────────────────────────

TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": {
        "skip_to_content": "Skip to main content",
        "sign_in": "Sign In",
        "sign_in_to_continue": "Sign in to continue",
        "sign_in_form": "Sign-in form",
        "authorization_request": "Authorization Request",
        "wants_access": "wants access to your",
        "login_context_copy": (
            "Review the client application below, then sign in to continue. "
            "This mirrors the familiar OAuth experience where the identity "
            "provider shows who is asking and what access is being requested."
        ),
        "requesting_application": "Requesting application",
        "requesting_access": "This app is requesting access to:",
        "requested_permissions": "Requested permissions",
        "unknown_host": "Unknown redirect host",
        "email": "Email",
        "email_placeholder": "you@example.com",
        "password": "Password",
        "password_placeholder": "••••••••",
        "authorize_sign_in": "Authorize And Sign In",
        "authorizing_message": (
            "You are authorizing {client_name} to access the permissions shown on the left."
        ),
        "login_disclosure": (
            "Only configured scopes for this application are shown. "
            "If the request looks unexpected, close this page and contact your administrator."
        ),
        # MFA
        "mfa_title": "Multi-Factor Authentication",
        "mfa_context_copy": (
            "Complete multi-factor verification to continue the authorization request securely."
        ),
        "mfa_form": "MFA verification form",
        "mfa_disclosure": (
            "If you did not expect this authorization request,"
            " close this window and contact your administrator."
        ),
        "mfa_setup_title": "Set up Google Authenticator",
        "mfa_verify_title": "Enter your authenticator code",
        "mfa_setup_subtitle": (
            "Your organization requires multi-factor authentication"
            " before {client_name} can be authorized."
        ),
        "mfa_verify_subtitle": (
            "Use the current 6-digit code from Google Authenticator, "
            "or enter one of your backup codes, to continue authorizing {client_name}."
        ),
        "qr_alt": "Authenticator setup QR code",
        "setup_steps": "Setup instructions",
        "setup_step_1": "Open Google Authenticator and scan this QR code.",
        "setup_step_2": "Choose Enter a setup key.",
        "setup_step_3": "Use your email address as the account name.",
        "setup_step_4": (
            "If scanning is not available, paste the setup key"
            " below, then enter the 6-digit code here."
        ),
        "manual_setup_key": "Manual setup key",
        "code_label_setup": "Authenticator code",
        "code_label_verify": "Authenticator or backup code",
        "code_placeholder_setup": "123456",
        "code_placeholder_verify": "123456 or ABCD-EFGH-IJKL",
        "verify_setup": "Verify And Finish Setup",
        "verify_continue": "Verify And Continue",
        # Consent
        "consent_title": "Authorize",
        "consent_required": "Consent Required",
        "consent_heading": "wants to access your account.",
        "consent_context_copy": (
            "Review the permissions this application is requesting before you approve."
        ),
        "approve_access": "Approve access",
        "approve_form": "Approval form",
        "deny_form": "Deny form",
        "signed_in_as": "Signed in as",
        "consent_allow_message": (
            "By clicking Authorize, you allow {client_name}"
            " to access the permissions shown on the left."
        ),
        "authorize": "Authorize",
        "deny": "Deny",
        "consent_disclosure": (
            "You can revoke this access at any time from your account settings."
        ),
        # Transition
        "redirecting_to": "Redirecting to",
        "auth_success": "Authentication successful",
        "transition_message": (
            "{product_name} has verified your sign-in."
            " We’re now redirecting you back to"
            " {client_name}."
        ),
        "redirect_note": ("If the redirect does not happen automatically, continue manually."),
        "continue_to": "Continue to",
        # Logged out
        "signed_out": "Signed out",
        "signed_out_heading": "You have been signed out",
        "signed_out_message": (
            "{product_name} has ended your browser session."
            " The next time you sign in from a client app,"
            " you will be asked to authenticate again."
        ),
        "close_or_continue": ("You can close this window, or continue back to {client_name}."),
        # Backup codes
        "backup_codes_title": "Save your backup codes",
        "recovery_codes": "Recovery Codes",
        "backup_codes_heading": ("Save these backup codes before you continue."),
        "backup_codes_context": (
            "You can use each code once if you lose access to"
            " Google Authenticator for your"
            " {product_name} account."
        ),
        "authorization_lc": "authorization",
        "backup_codes_ready": "Backup codes ready",
        "backup_codes_shown_once": (
            "These codes are shown only once. Store them somewhere safe before you continue."
        ),
        "backup_codes_copyable": "Backup codes, copyable",
        "backup_codes_note": ("Each backup code works once and will be invalidated after use."),
        "backup_codes_saved": "I saved my backup codes",
    }
}


def _get_translations(lang: str = "en") -> dict[str, str]:
    return TRANSLATIONS.get(lang, TRANSLATIONS["en"])


class _TranslationProxy:
    """Attribute-access wrapper over the translations dict for template use."""

    def __init__(self, d: dict[str, str]):
        self._d = d

    def __getattr__(self, key: str) -> str:
        try:
            return self._d[key]
        except KeyError:
            return key


def _safe_logo_url(raw_url: Optional[str]) -> Optional[str]:
    if not raw_url:
        return None
    candidate = str(raw_url).strip()
    parsed = urlparse(candidate)
    allowed_schemes = {"https", "http"} if settings.is_development else {"https"}
    if parsed.scheme not in allowed_schemes or not parsed.netloc:
        return None
    return candidate


def _safe_redirect_url(raw_url: Optional[str]) -> str:
    if not raw_url:
        return "/"
    candidate = str(raw_url).strip()
    parsed = urlparse(candidate)
    scheme = (parsed.scheme or "").lower()
    if not scheme or scheme in _DANGEROUS_URI_SCHEMES:
        return "/"
    return candidate


def _product_logo_url() -> str:
    return f"{settings.ADMIN_CONSOLE_URL.rstrip('/')}/logo.png"


def _build_scopes(requested_scopes: list[str]) -> list[dict[str, str]]:
    return [
        {
            "label": SCOPE_LABELS.get(
                s,
                (
                    s.replace("_", " ").replace(":", " ").title(),
                    "Access requested by this application.",
                ),
            )[0],
            "description": SCOPE_LABELS.get(
                s,
                (
                    s.replace("_", " ").replace(":", " ").title(),
                    "Access requested by this application.",
                ),
            )[1],
        }
        for s in requested_scopes
    ]


def _redirect_host(redirect_uri: str) -> str:
    return redirect_uri.split("/")[2] if "://" in redirect_uri else redirect_uri


def _base_context(auth_state: dict, lang: str = "en") -> dict:
    t = _TranslationProxy(_get_translations(lang))
    client_name = auth_state.get("client_name") or "Application"
    redirect_uri = auth_state.get("redirect_uri") or ""
    return {
        "t": t,
        "lang": lang,
        "product_name": PRODUCT_NAME,
        "product_tagline": PRODUCT_TAGLINE,
        "product_logo_url": _product_logo_url(),
        "client_name": client_name,
        "client_logo_url": _safe_logo_url(auth_state.get("client_logo_url")),
        "redirect_host": _redirect_host(redirect_uri),
        "scopes": _build_scopes(auth_state.get("requested_scopes") or ["openid"]),
    }


def render_authorize_login_page(
    *,
    tx_id: str,
    csrf_token: str,
    auth_state: dict,
    error_message: Optional[str] = None,
) -> str:
    ctx = _base_context(auth_state)
    ctx.update(tx_id=tx_id, csrf_token=csrf_token, error_message=error_message)
    return _jinja_env.get_template("auth/login.html").render(ctx)


def render_authorize_mfa_page(
    *,
    tx_id: str,
    csrf_token: str,
    challenge_token: str,
    auth_state: dict,
    challenge_type: str,
    manual_entry_key: Optional[str] = None,
    qr_code_data_url: Optional[str] = None,
    error_message: Optional[str] = None,
) -> str:
    ctx = _base_context(auth_state)
    t = ctx["t"]
    client_name = ctx["client_name"]
    if challenge_type == "setup":
        page_title = t.mfa_setup_title
        page_subtitle = t.mfa_setup_subtitle.replace("{client_name}", client_name)
        code_label = t.code_label_setup
        submit_label = t.verify_setup
    else:
        page_title = t.mfa_verify_title
        page_subtitle = t.mfa_verify_subtitle.replace("{client_name}", client_name)
        code_label = t.code_label_verify
        submit_label = t.verify_continue
    ctx.update(
        tx_id=tx_id,
        csrf_token=csrf_token,
        challenge_token=challenge_token,
        challenge_type=challenge_type,
        manual_entry_key=manual_entry_key,
        qr_code_data_url=qr_code_data_url,
        error_message=error_message,
        page_title=page_title,
        page_subtitle=page_subtitle,
        code_label=code_label,
        submit_label=submit_label,
    )
    return _jinja_env.get_template("auth/mfa.html").render(ctx)


def render_authorize_consent_page(
    *,
    tx_id: str,
    csrf_token: str,
    auth_state: dict,
    user_email: str,
) -> str:
    ctx = _base_context(auth_state)
    ctx.update(tx_id=tx_id, csrf_token=csrf_token, user_email=user_email)
    return _jinja_env.get_template("auth/consent.html").render(ctx)


def render_authorize_transition_page(*, redirect_url: str, auth_state: dict) -> str:
    ctx = _base_context(auth_state)
    ctx["redirect_url"] = _safe_redirect_url(redirect_url)
    return _jinja_env.get_template("auth/transition.html").render(ctx)


def render_logged_out_page(
    *, redirect_url: Optional[str] = None, client_name: Optional[str] = None
) -> str:
    t = _TranslationProxy(_get_translations("en"))
    ctx = {
        "t": t,
        "lang": "en",
        "product_name": PRODUCT_NAME,
        "product_tagline": PRODUCT_TAGLINE,
        "product_logo_url": _product_logo_url(),
        "client_name": client_name or "your application",
        "redirect_url": _safe_redirect_url(redirect_url) if redirect_url else None,
    }
    return _jinja_env.get_template("auth/logged_out.html").render(ctx)


def render_authorize_backup_codes_page(
    *,
    redirect_url: str,
    auth_state: dict,
    backup_codes: list[str],
) -> str:
    ctx = _base_context(auth_state)
    ctx.update(
        redirect_url=_safe_redirect_url(redirect_url),
        backup_codes=backup_codes,
    )
    return _jinja_env.get_template("auth/backup_codes.html").render(ctx)


def login_error_page(tx_id: str, error_msg: str) -> str:
    encoded_tx = quote(tx_id, safe="")
    encoded_error = quote(error_msg, safe="")
    target_url = f"/api/v1/authorize/login-page?tx={encoded_tx}&error={encoded_error}"
    return _jinja_env.get_template("auth/error_redirect.html").render(target_url=target_url)

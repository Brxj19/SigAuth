"""Application configuration using Pydantic Settings."""

from urllib.parse import urlparse

from pydantic_settings import BaseSettings

INSECURE_ADMIN_SECRETS = frozenset(
    {
        "",
        "changeme",
        "changeme_admin_secret!",
        "secret",
        "password",
        "admin",
    }
)

DEFAULT_CSP_POLICY = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: https:; "
    "frame-ancestors 'none'; "
    "form-action 'self'"
)


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Runtime environment: development | test | staging | production
    ENVIRONMENT: str = "development"

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://localhost:5432/idp"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # JWT / RSA Keys
    RSA_PRIVATE_KEY_PATH: str = "secrets/private.pem"
    RSA_PUBLIC_KEY_PATH: str = "secrets/public.pem"
    ISSUER_URL: str = "http://localhost:8000"
    ADMIN_CONSOLE_URL: str = "http://localhost:3000"
    ID_TOKEN_LIFETIME: int = 3600
    ACCESS_TOKEN_LIFETIME: int = 3600
    BROWSER_SSO_TTL_SECONDS: int = 43200
    MAX_CONCURRENT_BROWSER_SESSIONS: int = 5
    SESSION_BIND_USER_AGENT: bool = True

    # Admin seed & cryptographic root secret
    ADMIN_EMAIL: str = "admin@internal.com"
    ADMIN_SECRET: str = "changeme_admin_secret!"

    # Security headers & CSP
    CSP_POLICY: str = DEFAULT_CSP_POLICY
    CSP_REPORT_URI: str = ""

    # Rate limiting & proxy trust
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_FAIL_CLOSED: bool = False
    TRUSTED_PROXIES: str = ""

    # Password breach checking (HaveIBeenPwned k-anonymity API)
    PASSWORD_HIBP_ENABLED: bool = True
    PASSWORD_HIBP_URL: str = "https://api.pwnedpasswords.com/range/"
    PASSWORD_HIBP_TIMEOUT_SECONDS: float = 3.0

    # SMTP
    SMTP_HOST: str = "localhost"
    SMTP_PORT: int = 1025
    SMTP_USER: str = ""
    SMTP_PASS: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = "noreply@internal.com"
    SMTP_USE_TLS: bool = False
    SMTP_STARTTLS: bool = False
    SMTP_TIMEOUT_SECONDS: int = 30
    EMAIL_MAX_ATTEMPTS: int = 3
    EMAIL_RETRY_BACKOFF_SECONDS: int = 60
    EMAIL_VERIFICATION_OTP_TTL_MINUTES: int = 10

    # Password and onboarding policy
    PASSWORD_MAX_AGE_DAYS: int = 90
    PASSWORD_EXPIRY_GRACE_DAYS: int = 7
    PASSWORD_SETUP_TOKEN_TTL_HOURS: int = 72
    INVITATION_LINK_TTL_HOURS: int = 72

    # Logging
    LOG_LEVEL: str = "INFO"
    SLOW_QUERY_THRESHOLD_MS: int = 500

    # Feature flags
    ACCESS_TOKENS_ENABLED: bool = True
    REFRESH_TOKENS_ENABLED: bool = True

    # Billing / payments
    PAYMENTS_PROVIDER: str = "demo"
    BILLING_CURRENCY: str = "INR"
    SUBSCRIPTION_CYCLE_DAYS: int = 30
    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: str = ""
    SOFT_DELETE_RETENTION_DAYS: int = 90

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": True,
    }

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.strip().lower() == "production"

    @property
    def is_development(self) -> bool:
        return self.ENVIRONMENT.strip().lower() == "development"

    @property
    def is_hardened_env(self) -> bool:
        """True for staging and production environments where strict guards apply."""
        return self.ENVIRONMENT.strip().lower() in {"staging", "production"}

    @property
    def trusted_proxies_set(self) -> set[str]:
        return {ip.strip() for ip in self.TRUSTED_PROXIES.split(",") if ip.strip()}


_VALID_ENVIRONMENTS = frozenset({"development", "test", "staging", "production"})


def validate_security_configuration(cfg: Settings) -> None:
    """Validate security-critical settings at startup (SEC-02, SEC-08, SEC-10)."""
    env = (cfg.ENVIRONMENT or "").strip().lower()
    if env not in _VALID_ENVIRONMENTS:
        raise RuntimeError(
            f"Invalid ENVIRONMENT='{cfg.ENVIRONMENT}': must be one of "
            "development, test, staging, production."
        )

    # Guard CSP_POLICY against header injection
    if "\r" in cfg.CSP_POLICY or "\n" in cfg.CSP_POLICY:
        raise RuntimeError("Invalid CSP_POLICY: newline characters are not permitted.")

    # Guard CSP_REPORT_URI against directive/header injection and scheme-relative URLs
    report_uri = (cfg.CSP_REPORT_URI or "").strip()
    if report_uri:
        if any(ch in report_uri for ch in ("\r", "\n", ";", ",", " ", "\t")):
            raise RuntimeError(
                "Invalid CSP_REPORT_URI: whitespace, commas, semicolons, and newlines are forbidden."
            )
        if report_uri.startswith("//"):
            raise RuntimeError(
                "Invalid CSP_REPORT_URI: scheme-relative URLs ('//...') are not permitted."
            )
        if not report_uri.startswith("/"):
            parsed_report = urlparse(report_uri)
            allowed_schemes = {"https"} if cfg.is_hardened_env else {"https", "http"}
            if parsed_report.scheme not in allowed_schemes or not parsed_report.netloc:
                raise RuntimeError(
                    "Invalid CSP_REPORT_URI: must be a relative path or valid HTTPS URL."
                )

    # Guard HIBP URL against SSRF/invalid scheme
    if cfg.PASSWORD_HIBP_ENABLED:
        hibp_url = (cfg.PASSWORD_HIBP_URL or "").strip()
        parsed_hibp = urlparse(hibp_url)
        allowed_hibp_schemes = {"https"} if cfg.is_hardened_env else {"https", "http"}
        if (
            parsed_hibp.scheme not in allowed_hibp_schemes
            or not parsed_hibp.netloc
            or parsed_hibp.username
            or parsed_hibp.password
        ):
            raise RuntimeError(
                "Invalid PASSWORD_HIBP_URL: must be a valid HTTPS URL without embedded credentials."
            )

    if cfg.is_hardened_env:
        secret = (cfg.ADMIN_SECRET or "").strip()
        if secret.lower() in INSECURE_ADMIN_SECRETS or len(secret) < 32:
            raise RuntimeError(
                f"Refusing to start in {env}: ADMIN_SECRET must be a strong secret "
                "(at least 32 characters and not a known default value)."
            )
        if not cfg.ISSUER_URL.strip().lower().startswith("https://"):
            raise RuntimeError(f"Refusing to start in {env}: ISSUER_URL must use https://.")


settings = Settings()

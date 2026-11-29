# Feature: SMS OTP / SMS MFA

**Status:** Draft
**Priority:** P3 (Tier 3 — scale & differentiation)
**Depends on:** MFA infrastructure, Org policies (Tier 2), Observability (OBS-01)

## Overview

SMS-based authentication provides one-time passwords (OTPs) via text message for MFA or as a primary login method. While less secure than TOTP or passkeys (SIM swapping, SS7 attacks), SMS is the most universally accessible MFA method — every phone has SMS, not every phone has an authenticator app. Many enterprise compliance frameworks still list SMS as an acceptable MFA factor.

Vaultic should support SMS MFA while guiding users toward stronger alternatives. The UI should label it as "less secure than authenticator app or passkey."

---

## Requirements

### SMS-01: SMS Provider Integration (HIGH)

- The system MUST support SMS delivery via pluggable providers:
  - **Twilio** (default, most widely used)
  - **AWS SNS** (for AWS-centric deployments)
  - **Provider interface** for custom integrations
- Configuration via settings: `SMS_PROVIDER`, `SMS_API_KEY`, `SMS_FROM_NUMBER`.
- Provider interface:
  ```python
  class SMSProvider(ABC):
      async def send(self, to: str, message: str) -> bool: ...
  ```

### SMS-02: OTP Generation and Verification (HIGH)

- OTPs MUST be 6-digit numeric codes.
- OTPs MUST be generated using `secrets.randbelow(1_000_000)` (cryptographic randomness).
- OTPs MUST be stored in Redis: key = `sms_otp:{phone_hash}`, value = `{otp_hash, attempts, created_at}`, TTL = 5 minutes.
- The stored value MUST be the HMAC-SHA256 hash of the OTP (plaintext is sent via SMS, not stored).
- Verification MUST be timing-safe (`hmac.compare_digest`).
- Maximum 3 verification attempts per OTP. After 3 failures, the OTP is invalidated.

### SMS-03: SMS as MFA (HIGH)

- Users MUST be able to register a phone number as an MFA method.
- Phone number registration MUST be verified (send an OTP to confirm ownership).
- After password verification, the hosted MFA page MUST show "Send SMS code to +1•••••1234" as an option.
- The user enters the 6-digit code to complete authentication.
- If the user has TOTP, passkey, AND SMS registered, all three MUST be offered as choices.

### SMS-04: SMS as Primary Auth (MEDIUM)

- The system SHOULD support SMS OTP as a primary login method (passwordless).
- Flow: user enters phone number → receives OTP → enters OTP → authenticated.
- This requires a `phone_number` field on the users table.
- SMS primary auth MUST be configurable per org (`sms_login_enabled`).

### SMS-05: Phone Number Management (MEDIUM)

- Users MUST be able to add, change, and remove their phone number.
- Phone numbers MUST be stored in E.164 format (`+15551234567`).
- Phone number changes MUST require re-verification (new OTP to new number).
- Removing the phone number MUST be blocked if it's the only MFA method and the org requires MFA.
- Phone numbers MUST be stored encrypted at rest (they're PII).

### SMS-06: Rate Limiting (HIGH)

- SMS sending MUST be aggressively rate-limited (SMS costs money):
  - 3 OTPs per phone number per 10 minutes
  - 5 OTPs per phone number per hour
  - 50 OTPs per org per hour
- Exceeding the limit returns a user-visible error: "Too many attempts. Try again in X minutes."
- Rate limits use Redis counters.

### SMS-07: Security Warnings (MEDIUM)

- The admin console MUST show a warning when SMS MFA is enabled: "SMS is vulnerable to SIM swapping. Consider recommending authenticator apps or passkeys."
- The user-facing MFA setup page SHOULD label SMS as "Standard security" and TOTP/passkeys as "Recommended."
- Org admins MUST be able to disable SMS as an MFA method entirely via org policies.

---

## Out of Scope

- Voice call OTP — Tier 3+
- WhatsApp / Signal OTP — not standard
- Phone number as username (phone-first login) — different UX model, not planned
- Short codes (5-digit SMS sender numbers) — requires carrier registration
- SMS delivery receipts (delivery confirmation from the carrier) — provider-dependent, not reliable

---

## Decisions (resolved)

- [x] **Built-in providers:** Pluggable `SmsProvider` interface with lightweight HTTP-based Twilio + AWS SNS + generic webhook adapters (using `httpx` directly instead of heavy vendor SDKs). Self-hoster supplies credentials.
- [x] **Searchable phone numbers:** Store `phone_encrypted` (AEAD/Fernet) + `phone_hmac` (HMAC-SHA-256 of normalized E.164 using a dedicated search pepper) for exact-match lookup (blind-index pattern).
- [x] **SMS cost tracking:** Log SMS count + country prefix in usage metrics (for Cloud overage/pass-through billing + anti-SMS-pumping geo/rate caps). Self-hosters pay their own provider directly. Mandatory anti-toll-fraud rate limits per IP, phone number, and country prefix.

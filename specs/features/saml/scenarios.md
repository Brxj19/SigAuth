# Scenarios: SAML 2.0

## SAML-01: SP-Initiated SSO

### Scenario: User authenticates via enterprise IdP
**Given** org X has a SAML connection to Okta configured
**And** user `alice@enterprise.com` exists in Okta
**When** Alice accesses a SaaS app that uses Vaultic, and the app redirects to Vaultic
**Then** Vaultic redirects Alice to Okta's SSO URL with an AuthnRequest
**And** after Okta authentication, Okta POSTs a SAML Response to Vaultic's ACS
**And** Vaultic validates the assertion, creates/links Alice, and issues an OIDC auth code

---

## SAML-02: Assertion validation

### Scenario: Valid signed assertion accepted
**Given** a SAML Response signed with the configured IdP certificate
**When** the ACS endpoint receives it
**Then** the signature is validated and the user is logged in

### Scenario: Invalid signature rejected
**Given** a SAML Response signed with an unknown certificate
**When** the ACS endpoint receives it
**Then** the system responds with HTTP 403 and logs the rejection

### Scenario: Expired assertion rejected
**Given** a SAML Response with `NotOnOrAfter` in the past (beyond 60s clock skew)
**When** the ACS endpoint receives it
**Then** the system rejects it with an error

### Scenario: Replayed assertion rejected
**Given** a SAML Response with assertion ID `_abc123` was already processed
**When** the same assertion is submitted again
**Then** the system rejects it as a replay

---

## SAML-04: Attribute mapping

### Scenario: Standard Okta attributes mapped correctly
**Given** Okta sends assertion with attributes `email`, `firstName`, `lastName`
**When** the assertion is processed
**Then** the user record has the correct email, first_name, and last_name

### Scenario: Custom attribute mapping
**Given** an admin configured email mapping as `urn:oid:0.9.2342.19200300.100.1.3`
**When** an assertion arrives with that attribute
**Then** the value is correctly used as the user's email

---

## SAML-05: User provisioning

### Scenario: JIT provisioning creates new user
**Given** JIT is enabled on the SAML connection
**And** no user with email `newuser@enterprise.com` exists
**When** a valid assertion arrives for `newuser@enterprise.com`
**Then** a new user is created in the org with `password_hash = NULL`
**And** a `user_identity` record links the user to the SAML provider

### Scenario: JIT disabled rejects unknown user
**Given** JIT is disabled on the SAML connection
**And** no user with email `unknown@enterprise.com` exists
**When** a valid assertion arrives
**Then** the system returns an error indicating the user is not provisioned

### Scenario: Existing user linked on first SAML login
**Given** user `bob@enterprise.com` already exists (created via password)
**When** Bob logs in via SAML for the first time
**Then** a `user_identity` is created linking Bob to the SAML provider
**And** Bob's existing account is used (not a new account)

---

## SAML-06: SP metadata

### Scenario: SP metadata is valid XML
**Given** a SAML connection is configured
**When** `GET /api/v1/auth/saml/{connection_id}/metadata` is called
**Then** the response is valid XML with Entity ID, ACS URL, and NameID format

---

## SAML-07: IdP-initiated SSO

### Scenario: IdP-initiated flow accepted when enabled
**Given** a SAML connection has IdP-initiated SSO enabled
**When** a SAML Response arrives without a prior AuthnRequest
**Then** the assertion is validated and the user is logged in

### Scenario: IdP-initiated flow rejected when disabled
**Given** a SAML connection has IdP-initiated SSO disabled
**When** a SAML Response arrives without a prior AuthnRequest
**Then** the system rejects it with an error

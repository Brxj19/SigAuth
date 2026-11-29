# Scenarios: Billing Rework

## BILL-01: Plan Management

### Scenario: Org upgrades from Free to Pro
**Given** org Acme is on the Free plan
**When** the admin clicks "Upgrade to Pro" and completes Stripe Checkout
**Then** Acme's subscription changes to Pro with immediate effect
**And** the invoice is prorated for the remaining billing period
**And** MAU limit increases to 100K and SAML connections are enabled

### Scenario: Org downgrades from Pro to Free
**Given** org Acme is on the Pro plan
**When** the admin downgrades via Stripe Customer Portal
**Then** the downgrade takes effect at the end of the current billing cycle
**And** if Acme has >10K MAU, a warning shows: "Some users may lose access"

---

## BILL-02: Stripe Webhooks

### Scenario: Payment succeeds
**Given** Stripe charges Acme's card for the monthly Pro subscription
**When** `invoice.paid` webhook arrives
**Then** the subscription status is updated to `active`
**And** the invoice is stored locally with Stripe reference

### Scenario: Payment fails and dunning begins
**Given** Acme's card is declined
**When** `invoice.payment_failed` webhook arrives
**Then** Acme's subscription status changes to `past_due`
**And** the org admin receives an email: "Payment failed — update your payment method"

---

## BILL-03: Usage Metering

### Scenario: MAU reported to Stripe
**Given** org Acme had 5,000 unique users log in this month
**When** the daily metering job runs
**Then** `5000` is reported to Stripe as the current period's MAU usage
**And** the monthly invoice reflects the usage

### Scenario: Same user counted once
**Given** user Alice logged in 30 times this month
**Then** she counts as 1 MAU for Acme

### Scenario: MAU visible to org admin
**Given** the billing dashboard for Acme
**Then** it shows: "7,500 / 100,000 MAU used this month" with a progress bar

---

## BILL-06: Dunning

### Scenario: 14-day grace period then restriction
**Given** Acme's payment failed on Nov 1
**And** Stripe retries failed on Nov 4 and Nov 8
**When** Nov 15 arrives (14 days)
**Then** Acme is restricted to Free plan limits
**And** SAML connections are disabled (shown as "License required")
**And** existing users can still log in (no lockout)
**And** no data is deleted

### Scenario: Payment recovery lifts restriction
**Given** Acme is in restricted state
**When** the admin updates their card and payment succeeds
**Then** the restriction is lifted immediately
**And** SAML connections are re-enabled
**And** full Pro plan limits are restored

---

## BILL-07: License Keys

### Scenario: Self-hosted instance validates license
**Given** a self-hosted Vaultic instance with a valid license key
**When** the instance starts
**Then** the license JWT is verified (signature + expiry)
**And** SAML and SCIM features are enabled based on `features` claim

### Scenario: Expired license degrades gracefully
**Given** a self-hosted instance with an expired license
**When** the daily validation check runs
**Then** the admin console shows "License expired — SAML and premium features will be disabled"
**And** existing SAML sessions continue to work (no immediate disruption)
**And** new SAML connections cannot be created

---

## BILL-04: Enterprise Add-Ons

### Scenario: Adding a SAML connection is metered
**Given** Acme is on Pro with 1 SAML connection ($50/month add-on)
**When** they add a second SAML connection
**Then** the add-on quantity increases to 2
**And** the next invoice shows: "SAML SSO connections: 2 × $50 = $100"

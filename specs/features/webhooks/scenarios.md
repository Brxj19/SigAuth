# Scenarios: Webhooks

## WH-01: Registration

### Scenario: Create webhook with event filter
**Given** an org admin
**When** they create a webhook for `["user.created", "user.deleted"]` at `https://app.example.com/hooks`
**Then** the webhook is created with a generated HMAC secret
**And** a `webhook.test` event is delivered to verify the URL

### Scenario: Reject private IP webhook URL
**Given** an org admin
**When** they create a webhook pointing to `http://192.168.1.100/hooks`
**Then** the system rejects with "Webhook URL must not point to a private network"

---

## WH-02: Event delivery

### Scenario: User creation triggers webhook
**Given** org X has a webhook subscribed to `user.created`
**When** a new user is created in org X
**Then** a POST is sent to the webhook URL with the user data
**And** the payload includes `event_type`, `event_id`, `timestamp`, `org_id`, `user_id`, `email`

### Scenario: Wildcard webhook receives all events
**Given** org X has a webhook subscribed to `["*"]`
**When** any event occurs in org X (user login, role change, etc.)
**Then** the webhook receives a delivery for that event

---

## WH-03: Signature verification

### Scenario: Signature is valid HMAC-SHA256
**Given** a webhook with secret `s3cr3t`
**When** a delivery is sent
**Then** `X-Vaultic-Signature` header contains `sha256={HMAC-SHA256(secret, body)}`
**And** the recipient can verify by computing the same HMAC

---

## WH-04: Retry policy

### Scenario: Failed delivery is retried
**Given** a webhook endpoint returns HTTP 500
**When** the delivery fails
**Then** a retry is scheduled for 60 seconds later
**And** up to 5 more retries follow with exponential backoff

### Scenario: Permanently failed delivery marked dead
**Given** a webhook delivery has failed 6 times
**When** the last retry fails
**Then** the delivery status is set to `dead`
**And** no more retries are scheduled

### Scenario: Auto-disable after consecutive failures
**Given** a webhook has 10 consecutive `dead` deliveries
**When** the 10th delivery dies
**Then** the webhook is auto-disabled
**And** the org admin receives a notification

---

## WH-05: Delivery logging

### Scenario: Admin views delivery history
**Given** an org admin opens the webhook detail page
**When** the delivery history loads
**Then** each delivery shows: event type, status (delivered/failed/dead), HTTP status, timestamp

### Scenario: Admin redelivers a failed webhook
**Given** a delivery with status `dead`
**When** the admin clicks "Redeliver"
**Then** the same event is sent to the webhook URL again as a new delivery

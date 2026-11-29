# Spec Guide — How We Write Specs

## Principles

1. **Spec before code.** Every feature gets a spec before implementation begins.
2. **Tests from scenarios.** Given/When/Then scenarios in the spec become test cases.
3. **Specs are living documents.** Update them when requirements change, don't create new ones.
4. **Be precise, not verbose.** A 50-line spec that's clear beats a 500-line spec that's vague.

## Folder Structure

```
specs/
├── PRODUCT_SPEC.md           ← Product vision, feature tiers, what's in/out
├── SPEC_GUIDE.md             ← This file
├── features/
│   └── <feature-name>/
│       ├── spec.md           ← Requirements
│       ├── api.md            ← API contracts (optional — only for API features)
│       └── scenarios.md      ← Given/When/Then test scenarios
├── architecture/
│   └── <topic>.md            ← Architecture decisions and designs
└── decisions/
    └── ADR-NNN-<title>.md    ← Architecture Decision Records
```

## Requirement Keywords (RFC 2119)

Use these words with their precise meanings:

| Keyword | Meaning |
|---|---|
| **MUST** | Absolute requirement. If the implementation doesn't do this, it's a bug. |
| **MUST NOT** | Absolute prohibition. If the implementation does this, it's a bug. |
| **SHOULD** | Recommended. Can be omitted with good reason, but the reason must be documented. |
| **SHOULD NOT** | Discouraged. Can be done with good reason, but the reason must be documented. |
| **MAY** | Optional. Can be included or omitted at the implementer's discretion. |

## Feature Spec Template (`spec.md`)

```markdown
# Feature: <Name>

**Status:** Draft | Ready | In Progress | Done
**Priority:** P0 (launch-critical) | P1 (soon after launch) | P2 (later) | P3 (someday)
**Depends on:** <other feature specs, if any>

## Overview
One paragraph: what this feature is and why it matters.

## Requirements

### <Requirement Group>
- The system MUST ...
- The system SHOULD ...
- The system MAY ...

## Out of Scope
Things this feature explicitly does NOT cover.

## Open Questions
Decisions not yet made.
```

## Scenario Template (`scenarios.md`)

```markdown
# Scenarios: <Feature Name>

## Scenario: <descriptive name>
**Given** <precondition>
**When** <action>
**Then** <expected result>

## Scenario: <edge case>
**Given** <precondition>
**When** <action>
**Then** <expected result>
```

## API Spec Template (`api.md`)

```markdown
# API: <Feature Name>

## POST /api/v1/<endpoint>

**Auth:** Required | Public | Client credentials
**Rate limit:** X requests per Y per Z

### Request
\`\`\`json
{
  "field": "type — description"
}
\`\`\`

### Response (200)
\`\`\`json
{
  "field": "type — description"
}
\`\`\`

### Errors
| Status | Code | When |
|---|---|---|
| 400 | invalid_request | ... |
| 401 | unauthorized | ... |
```

## ADR Template (`ADR-NNN-title.md`)

```markdown
# ADR-NNN: <Title>

**Date:** YYYY-MM-DD
**Status:** Proposed | Accepted | Deprecated | Superseded by ADR-NNN

## Context
What is the issue we're deciding on?

## Decision
What did we decide?

## Consequences
What are the trade-offs?
```

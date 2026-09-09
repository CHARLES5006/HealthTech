# HealthTech Enhancement Log

## 2026-09-09 — Architecture audit checkpoint

- **Feature/work:** Completed the initial whole-project architecture and risk audit.
- **Reason:** Establish a source-of-truth map before adding doctor scheduling, flexible clinical forms, auditability, or other major healthcare features.
- **Affected apps:** `accounts`, `consultations`, `store`, `blog`, `payments`, `chat`, `config`.
- **Affected models:** No model changes in this checkpoint. Existing `Profile`, `DoctorProfile`, `Appointment`, `PatientVital`, `ConsultationNote`, `Prescription`, `PrescriptionItem`, `Referral`, `MedicationItem`, `StoreOrder`, `StoreOrderItem`, `Payment`, `Post`, `Comment`, and `Subscriber` were reviewed.
- **Migrations:** None created.
- **URLs:** No URL changes.
- **Templates:** No application template changes.
- **JavaScript/CSS:** No application JavaScript/CSS changes.
- **Tests:** No tests executed successfully in this checkpoint; existing test modules are largely placeholders and prior terminal execution did not provide usable output.
- **Security findings:** P0 risks recorded for public debug media, GET-capable appointment mutation, incomplete clinical-state authorization, inconsistent upload validation, and vendor cross-order authorization.
- **Data-integrity findings:** Appointment concurrency, clinical record auditability, payment idempotency/webhooks, order transitions, stock movement, and prescription fulfillment idempotency require follow-up.
- **Compatibility:** Existing routes, models, migrations, and workflows were intentionally left untouched.
- **Next checkpoint:** Implement P0 boundary hardening with focused tests before introducing scheduling or flexible clinical-form models.

## Planned checkpoints

### P0 — Boundary hardening

- Enforce POST-only state changes.
- Centralize appointment/clinical/vendor/payment access policies.
- Unify upload validation and private media delivery.
- Add authorization and IDOR regression tests.

### P1 — Doctor availability and booking integrity

- Add recurring availability rules and exceptions.
- Add a slot-generation service.
- Preserve existing appointment fields/routes.
- Add database/concurrency tests.

### P1 — Versioned clinical forms

- Add definitions, immutable versions, fields, responses, permissions, and audit events.
- Preserve structured vitals, prescriptions, appointments, and diagnoses.
- Add builder, preview, submission, historical rendering, and tests incrementally.

### P1/P2 — Clinical integrity and operations

- Add amendments/audit trail for clinical records.
- Harden prescription lifecycle and inventory movement.
- Add payment webhooks/history/receipts.
- Add private media storage and retention policy.

### P2 — Product improvements

- Persisted in-app notifications.
- Patient medical-record timeline.
- Queue/check-in workflow after appointment semantics are stable.
- Reusable note and prescription templates.

### P3 — Optional capabilities

- WebSocket chat.
- DRF/mobile API.
- Advanced analytics.
- Assistive AI features with clinical governance.

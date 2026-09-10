# HealthTech Enhancement Log

## 2026-09-10 — P0 boundary hardening implementation

- **Issues discovered:** Debug development URL wiring served the entire media root; consultation attachments were exposed through raw `.url` links; telehealth entry and referral viewing changed database state during GET; initial appointment uploads bypassed the stricter post-booking validator; clinical completion actions did not enforce appointment lifecycle states; vendor order access was line-based but exposed mixed-vendor order details and allowed order-wide stock/status mutation; vendors could edit unassigned medication records.
- **Files changed:** `config/urls.py`, new `config/views.py`, `consultations/views.py`, `consultations/urls.py`, new `consultations/upload_validation.py`, `consultations/forms.py`, `accounts/forms.py`, `accounts/views.py`, `blog/forms.py`, `store/forms.py`, `store/views.py`, clinical/store templates, `consultations/tests.py`, and `store/tests.py`.
- **Models changed:** None.
- **Migrations created:** None. No model schema changes were required.
- **URLs changed:** Added an authorized consultation attachment download route. Replaced the unrestricted debug `static()` media route with an authorization-aware development media handler. Existing appointment and store route names were preserved.
- **Views changed:** Removed GET-time telehealth status mutation, referral read mutation, and dashboard/detail appointment expiry writes. Added attachment authorization and lifecycle checks for prescription/vitals writes. Scoped vendor order details to owned lines and rejected mixed-vendor order-wide mutations. Closed the unassigned-medication vendor edit path.
- **Forms changed:** Centralized size, extension, and PDF/image content checks for attachments and reused image policy across profile, doctor signature, store, and blog forms. Initial appointment uploads now use the same attachment policy as post-booking uploads.
- **Templates changed:** Clinical attachment links now use the protected download endpoint; vendor order totals/items use the authorized visible item set.
- **Utilities/security helpers changed:** Added `consultations/upload_validation.py` and `config/views.py` for shared validation and protected development media delivery.
- **Tests added:** Regression coverage for GET mutation rejection, CSRF rejection, telehealth/referral non-mutation, authorized and unauthorized clinical attachment access, upload rejection, invalid clinical lifecycle writes, and cross-vendor mixed-order disclosure/mutation.
- **Security improvements:** Sensitive consultation files are no longer linked directly to storage URLs; anonymous and unrelated users receive no protected attachment response; GET requests no longer start consultations or mark referrals viewed; upload policy is consistent across entry points; vendor access cannot expose another vendor's order lines or mutate mixed-vendor stock.
- **Verification commands:** `py -m py_compile` passed for all modified Python modules. `py manage.py check`, `py manage.py showmigrations`, `py manage.py test`, and `py manage.py makemigrations --check` could not execute because the selected interpreter does not have Django installed (`ModuleNotFoundError: No module named 'django'`).
- **Pre-existing/environment failures:** Django runtime verification is blocked by the missing dependency/interpreter environment, not by a test failure introduced by this checkpoint. Runtime tests and migration inspection remain pending in an environment with the project's dependencies and database configuration.
- **Remaining P0 concerns:** Runtime tests are still required. The existing single order status cannot represent independent vendor fulfillment, so mixed-vendor order-wide transitions remain staff-only rather than being redesigned in P0. Appointment expiry remains a deferred operational concern because automatic expiry was removed from GET requests without introducing a scheduler.
- **Deferred P1/P2/P3 findings:** Doctor availability/scheduling, slot generation, custom clinical forms/versioning, queues, notifications, AI, analytics, WebSockets, DRF/mobile APIs, payment webhooks/idempotency, and broader clinical auditability were not implemented.
- **Compatibility:** Existing route names and model relationships were preserved. Public nonclinical media remains available in development through the guarded media handler; clinical media requires an authorized user and relation. P1 has not started.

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

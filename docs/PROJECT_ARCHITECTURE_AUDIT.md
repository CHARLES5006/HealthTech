# HealthTech Project Architecture Audit

**Audit date:** 2026-09-09  
**Mode:** Audit / plan only. No application behavior or database structure was changed during this audit.

## 1. Current Architecture

### Project and apps

- `config`: Django settings, root URL configuration, ASGI, and WSGI.
- `accounts`: registration, login/logout, profiles, role routing, dashboards, password reset, account deactivation, email notification helper, and profile signals.
- `consultations`: doctors, specialties, appointments, attachments, vitals, consultation notes, prescriptions, referrals, booking workflows, doctor portal, and related forms.
- `store`: medication catalog, categories, vendors, pharmacy orders, order items, stock changes, vendor/pharmacist workflows, and fulfillment forms.
- `blog`: posts, categories, comments, likes, subscriber records, article subscription workflow, and article emails.
- `payments`: Paystack initialization/callback flow and payment records linked to either an appointment or store order.
- `chat`: currently no implemented domain workflow, routes, or templates.

### Authentication and roles

Django's built-in `User` is the authentication principal. `accounts.Profile` is a one-to-one role/profile record with `patient`, `doctor`, `vendor`, and `admin` choices. `accounts.signals` creates profiles for new users and loads through `AccountsConfig.ready()`.

Role decorators in `accounts.decorators` protect patient, doctor, vendor, and admin views. Dashboard routing in `accounts.views.dashboard` uses `Profile.role`, with staff/superuser handling for administration. `DoctorProfile` is a separate one-to-one clinical profile linked to `User`. Vendor products use a nullable foreign key from `MedicationItem` to `User`.

### Core relationships

- `DoctorProfile.user -> User` one-to-one.
- `Appointment.patient -> User` foreign key.
- `Appointment.doctor -> DoctorProfile` foreign key.
- `AppointmentAttachment.appointment -> Appointment` foreign key.
- `PatientVital.patient -> User`, optional `recorded_by -> DoctorProfile`, optional `appointment -> Appointment`.
- `ConsultationNote.appointment -> Appointment` one-to-one.
- `Prescription.appointment -> Appointment` one-to-one, plus patient and doctor foreign keys.
- `PrescriptionItem.prescription -> Prescription` foreign key.
- `Referral` links referring doctor, target doctor, and patient.
- `MedicationItem.vendor -> User` nullable foreign key.
- `StoreOrder.patient -> User`, optional prescription, and `StoreOrderItem` lines.
- `Payment` has exactly one optional appointment or store-order target, enforced by a check constraint and one-to-one target fields.

### Request and workflow paths

#### Patient appointment path

Doctor directory -> appointment form -> `book_appointment` -> `AppointmentForm` validation -> atomic appointment and attachment creation -> pending appointment -> doctor status action -> patient status visibility -> Jitsi doctor portal/prescription completion.

The database has a conditional uniqueness constraint for active doctor/date/time slots. Forms also check doctor and patient clashes, but simultaneous booking still needs a transaction/locking strategy that is tested against the production database.

#### Doctor consultation path

Doctor dashboard -> availability toggle, direct booking, referral, appointment status, Jitsi portal, vitals, prescription, and completion actions. The consultation portal currently uses a deterministic Jitsi room name and does not persist a provider meeting URL.

#### Prescription and pharmacy path

Doctor creates consultation note, prescription, and prescription items in one transaction. Patient views a QR-enabled prescription and can create a `StoreOrder`. Store products are matched by name/generic name using exact or `icontains` matching. Vendors/staff update order status and stock deduction/restoration.

#### Payment path

Patient opens a payment URL for an appointment or order. `payments.views.start_payment` creates or reuses a `Payment`, calls Paystack transaction initialization, and redirects to the hosted authorization URL. The callback verifies reference, amount, currency, and success status server-side. No webhook or payment history/invoice workflow currently exists.

#### Notification path

`accounts.notifications.notify_on_commit` sends plain-text email after successful transactions. Current event coverage includes appointment requests/status changes/rescheduling, referrals, pharmacy order/status changes, blog subscriber publication emails, and profile role changes. There is no persisted in-app notification feed or SMS channel.

## 2. Current Frontend Architecture

- Django templates with `accounts/common.html` as the shared parent for rendered pages.
- Bootstrap 5.3.2 and Bootstrap Icons are loaded from CDN in the shared parent.
- Google Fonts are loaded from CDN.
- Shared local styles are in `static/css/healthtech.css`, `static/css/healthtech_dashboards.css`, and `static/css/admin_responsive.css`.
- Dashboard and main workflow templates use Bootstrap-compatible responsive layout, shared HealthTech classes, and page-specific markup.
- There are no project JavaScript source files; page behavior relies on Bootstrap JavaScript and the Jitsi external API on the doctor portal.
- Media is model-driven for profile pictures, signatures, blog images, product images, and consultation attachments.
- `todo.html` is project backlog prose, not a rendered application workflow.

## 3. Current Strengths

- Existing appointment, prescription, vitals, referral, pharmacy, role, payment, and email workflows are present.
- Appointment active-slot database uniqueness exists.
- Paystack verification compares stored reference, amount, currency, and success state.
- Password reset uses Django's built-in views.
- Account deactivation uses password confirmation and preserves the user record.
- Subscriber records are explicit and administrable.
- Shared template inheritance and design tokens reduce page-level inconsistency.
- Existing migrations preserve prior schema evolution rather than resetting data.

## 4. Weaknesses and Risks

### P0 — Critical before production clinical use

1. **Private medical media is publicly served in debug mode.** `config.urls` exposes `MEDIA_ROOT` while `DEBUG=True`; consultation attachments and signatures can contain sensitive information. Production must use authorization-checked delivery or private object storage.
2. **State mutation must be POST-only.** Appointment status mutation must be protected with `require_POST`; templates use POST, but the view must enforce it independently.
3. **Clinical workflow authorization is incomplete.** Prescription completion must reject pending, rejected, cancelled, and expired appointments. Sensitive object views require explicit ownership checks.
4. **Upload security needs one policy.** Initial appointment uploads do not use the same size/type validation as post-booking uploads. Add shared validation, content inspection, safe storage, and authorization.
5. **Vendor order authorization can cross vendor boundaries.** A vendor who owns one line must not be allowed to alter stock or status for unrelated vendor lines without an explicit business policy.
6. **Secrets and production settings need deployment controls.** Require environment configuration, rotate any exposed secrets, enforce production `DEBUG=False`, HTTPS, secure cookies, and allowed-host configuration.

### P1 — High value and safety-sensitive

1. Replace the boolean doctor availability flag as the scheduling authority with recurring availability rules and exceptions.
2. Add transaction/locking tests for simultaneous appointment booking.
3. Add validated appointment and pharmacy order transition policies.
4. Add immutable clinical audit records for vitals, notes, prescriptions, referrals, and status changes.
5. Make payment initialization idempotent under concurrent requests and add signed webhook handling.
6. Resolve role/profile capability conflicts with one authoritative policy service.
7. Add tests for authorization, IDOR, status transitions, uploads, payments, and migration behavior.
8. Add missing admin coverage for operational models and payment/order review.

### P2 — Useful product and operational improvements

1. Persisted in-app notifications with read/unread state and retention rules.
2. Patient EHR timeline assembled from structured notes, vitals, attachments, prescriptions, and appointments.
3. Prescription lifecycle, refill rules, and immutable medication snapshots.
4. Inventory movement ledger and stock reconciliation.
5. N+1 query improvements and pagination for blog, dashboards, and pharmacy lists.
6. Queue/check-in/no-show workflow after appointment semantics are stabilized.
7. Reusable prescription and clinical-note templates.
8. Private cloud media storage with retention and backup policies.

### P3 — Optional or later

1. WebSocket chat and richer video workflow.
2. DRF/mobile API and Postman collection.
3. Advanced reporting and analytics.
4. AI-assisted administrative/documentation tools with clinician review and governance.

## 5. Recommended Target Architecture

### Availability and scheduling

Introduce a small scheduling domain without replacing `Appointment`:

- `DoctorAvailabilityRule`: doctor, weekday, start/end time, timezone, duration, buffer, active flag.
- `DoctorAvailabilityException`: doctor, date/range, type (leave, holiday, blocked period), start/end, reason.
- Optional appointment start/end or calculated duration while preserving existing date/time fields for compatibility.

A slot service should calculate availability from rules, exceptions, existing active appointments, and booking policy. Booking should run in an atomic transaction and use database-supported locking/uniqueness. Existing `AppointmentForm` remains the validation entry point but delegates scheduling policy to the service.

### Flexible clinical forms

Do not replace structured vitals, prescriptions, appointments, or diagnoses with arbitrary JSON. Add reusable, versioned questionnaire infrastructure:

- `ClinicalFormDefinition`: owner/system scope, name, category, description, lifecycle status.
- `ClinicalFormVersion`: immutable published/draft version, version number, author, timestamps.
- `ClinicalFormField`: field key/type/label/help/required/order/validation/options, owned by a version.
- `ClinicalFormResponse`: patient, encounter/appointment, form version, responder, submitted data, timestamps, amendment state.
- `ClinicalFormAuditEvent`: actor, action, object, timestamp, and safe state metadata.

Published versions must be immutable. Historical responses must retain the form version/schema used at submission. Structured clinical fields such as vitals remain in `PatientVital` and should be linked or copied into responses only when clinically appropriate.

### Clinical integrity

Add audit/amendment services rather than allowing silent clinical overwrites. Every important clinical change should record actor, timestamp, affected object, action, and correction reason without logging unnecessary sensitive content.

### Payments

Retain the existing `Payment` model and route names. Add idempotency protection, payment lifecycle fields only if required, a signed webhook endpoint, atomic business-state updates, payment history, and receipts. Keep Paystack secrets server-side.

## 6. Safe Implementation Order

### Checkpoint 1 — Stabilize P0 boundaries

- Enforce POST on mutations.
- Centralize appointment transition and clinical-access policies.
- Apply shared upload validation.
- Fix vendor line authorization.
- Secure private media delivery.
- Add regression tests before model expansion.

### Checkpoint 2 — Scheduling

- Add availability rules/exceptions.
- Add slot service and frontend availability presentation.
- Preserve old appointment fields and routes.
- Add concurrency tests against the supported production database.

### Checkpoint 3 — Clinical form foundation

- Add definitions, versions, fields, responses, and migrations.
- Add role permissions and immutable published versions.
- Build a small builder/preview workflow.
- Add response validation and historical rendering.

### Checkpoint 4 — Clinical integration

- Keep `PatientVital` structured.
- Add optional form links to appointments/encounters.
- Add reusable note and prescription templates without autonomous prescribing.
- Add audit events and amendment workflow.

### Checkpoint 5 — Operations and UX

- Notification feed, reminders, queue decisions, inventory ledger, payment history, and private media storage.
- Add DRF only after internal workflows are stable.

## 7. Files Likely Affected by P0/P1 Work

- `config/settings.py`, `config/urls.py`, deployment environment configuration.
- `accounts/decorators.py`, `accounts/views.py`, `accounts/signals.py`, `accounts/admin.py`.
- `consultations/models.py`, `consultations/forms.py`, `consultations/views.py`, `consultations/urls.py`, upload and clinical templates.
- `store/models.py`, `store/views.py`, `store/forms.py`, `store/admin.py`.
- `payments/models.py`, `payments/views.py`, `payments/urls.py`, payment templates.
- New scheduling and clinical-form app or carefully scoped models in `consultations` after an architecture checkpoint.
- `tests.py` files or a dedicated test module for authorization, transitions, concurrency, uploads, payments, and clinical records.
- `docs/HEALTHTECH_ENHANCEMENT_LOG.md` for each implemented checkpoint.

## 8. Existing Functionality to Preserve

- Existing route names and namespaces.
- Patient and doctor appointment workflows.
- Conditional active appointment uniqueness.
- Jitsi doctor portal behavior until a replacement is explicitly approved.
- Structured `PatientVital`, `Prescription`, `PrescriptionItem`, `ConsultationNote`, and `Appointment` records.
- Pharmacy order and stock workflow while transition and ownership rules are hardened.
- Django authentication, role decorators, password reset, account deactivation, and email notification behavior.
- Existing migrations and user/media data.

## 9. Validation Plan

Before each implementation checkpoint:

- `py manage.py check`
- `py manage.py makemigrations --check --dry-run`
- targeted tests for changed workflows
- complete test suite
- URL reverse checks for every named route used by templates
- template compilation/render smoke tests
- authorization tests for every sensitive object
- migration inspection and non-destructive migration test
- responsive/accessibility review for changed templates

At audit time, the repository's test modules were largely placeholders and runtime command output was not available in the prior environment. No test is claimed as passing until it is executed successfully.

## 10. Decisions Needed Before Implementation

1. Should appointment payment be required before doctor approval, or merely recorded?
2. Should vendors own whole orders, or should each order line be fulfilled independently by its vendor?
3. What clinical roles besides patient, doctor, vendor, and admin are required?
4. Which availability timezone and appointment duration rules apply per doctor or clinic?
5. Which clinical forms are required for the first release?
6. What retention, amendment, audit, and private-media policy will the hospital require?
7. Is the first deployment single-organisation or multi-tenant?
8. Which supported database is the production concurrency target?

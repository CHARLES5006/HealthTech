---
name: healthtech-p0-boundary-hardening
description: "Harden the existing HealthTech Django application against P0 boundary-security risks. Use for public debug media, GET-based appointment mutations, clinical IDORs, inconsistent uploads, vendor cross-order access, authorization audits, focused security tests, and P0 verification. Do not implement P1 or later features."
argument-hint: "[optional scope, failing test, or audit finding]"
user-invocable: true
disable-model-invocation: false
---

# HealthTech P0 Boundary Hardening

## Outcome

Make the existing HealthTech Django application safer without changing business behavior unnecessarily. Produce a verified P0 checkpoint with focused code changes, regression tests, documentation, and a concise final report. Preserve existing routes and legitimate patient, doctor, vendor, and administrative workflows where possible.

This skill is strictly limited to:

- public debug media exposure
- GET-capable appointment or availability mutations
- incomplete clinical-state authorization and IDOR protection
- inconsistent upload validation and unsafe media access
- vendor cross-order, inventory, or medication authorization

Do not implement doctor availability design, slot generation, custom clinical forms, form versioning, queues, notifications, AI, analytics, DRF/mobile APIs, or other P1/P2/P3 work.

## Operating Rules

1. Inspect before editing. Identify the exact views, URLs, models, templates, settings, storage paths, and utilities that control the finding.
2. State one local hypothesis and one cheap check that could disconfirm it before the first edit.
3. Prefer the smallest change at the owning authorization or mutation boundary.
4. Enforce security server-side. Hidden links, disabled buttons, or template checks are not authorization.
5. Preserve public APIs, existing route names, model semantics, and legitimate workflows unless the security fix requires a compatibility-safe change.
6. Never assume an object is authorized from a user-supplied ID. Resolve the object and verify ownership, role, relationship, or administrative permission.
7. Do not weaken security to make an existing test pass. Distinguish pre-existing failures from regressions.
8. Do not create migrations unless a schema change is required for the P0 fix.
9. Do not expose medical files publicly for convenience.
10. After each substantive edit, run the narrowest executable validation available before expanding the scope.

## Procedure

### 1. Establish the checkpoint

Read the architecture audit and enhancement log. Confirm the requested work is P0 boundary hardening only. Record the current working-tree state and avoid reverting unrelated user changes.

Create a short inventory of the five findings:

| Finding                | Evidence to locate                                                                               |
| ---------------------- | ------------------------------------------------------------------------------------------------ |
| Debug media            | `DEBUG`, `MEDIA_ROOT`, `MEDIA_URL`, `static()` URL wiring, storage paths, deployment settings    |
| GET mutation           | appointment/availability URLs, views, redirects, forms, template links, state writes             |
| Clinical authorization | appointment, note, prescription, item, vital, referral, record, attachment access paths          |
| Upload validation      | every `FileField`/`ImageField`, forms, views, validators, storage and download paths             |
| Vendor boundary        | vendor ownership relationships and every order, medication, inventory, and detail mutation/query |

Before editing, write a falsifiable hypothesis such as: “The route is unsafe because this view writes state before checking `request.method`, and its template invokes it with a link.” Choose a cheap check, such as a focused test, URL inspection, or direct view call, that could disconfirm it.

### 2. Trace each P0 issue to its owner

For each finding, follow the request from URL to view to model/storage operation and template/client caller. Do not fix only the visible link if the backend accepts the unsafe request. Inspect neighboring tests and existing decorators/forms before introducing a new helper.

Document the exact files involved in the implementation plan. If the audit finding cannot be reproduced from the code, stop and report the evidence gap instead of guessing.

### 3. Convert state changes to POST-only

Find every appointment-related state write reachable through GET, including cancellation, approval, rejection, rescheduling, status changes, and availability changes.

For each operation:

1. Make the backend reject non-POST requests with the project’s established convention, preferably `require_POST` or an equivalent method guard.
2. Ensure the POST path validates the target object and the caller’s authorization before writing.
3. Preserve the route name and URL where practical so existing callers fail safely rather than silently changing behavior.
4. Replace state-changing template links with CSRF-protected forms or the existing project form pattern.
5. Keep GET requests safe and useful, for example by rendering a confirmation page or redirecting to the existing workflow.
6. Add tests for GET rejection, successful authorized POST, CSRF enforcement where the test setup supports it, and unauthorized POST rejection.

Do not convert read-only appointment pages to POST.

### 4. Enforce clinical object authorization

Audit both read and write operations for appointments, prescriptions, prescription items, vitals, consultation notes, referrals, medical records, and uploaded clinical documents.

For every endpoint, define the permitted relationship from the existing models:

- Patients may access only their own records and records explicitly belonging to their care relationship.
- Doctors may access only records permitted by their role and relationship to the patient.
- Vendors may not access unrelated clinical information.
- Administrators follow the project’s existing administrative authorization model.

Use object-level checks after lookup and before rendering, mutating, downloading, or deleting. Prefer querysets filtered by the authorized relationship when that is clear and safe; otherwise use a focused policy/decorator/helper consistent with the codebase. Return the project’s established 403/404 behavior without leaking object existence unnecessarily.

Test direct URL/ID manipulation for every affected object family. Include both read and write attempts, not just hidden-link scenarios.

### 5. Close vendor boundaries

Inspect the actual ownership relationship in the existing models. Do not add duplicate vendor models merely to enforce access.

For each vendor-facing order, order item, medication, inventory, and detail endpoint:

1. Resolve the vendor identity from the authenticated user and existing relationship.
2. Scope list and detail querysets to that vendor.
3. Check ownership again before mutation, download, fulfillment, or status changes.
4. Reject another vendor’s object ID even when the object exists.
5. Preserve legitimate vendor workflows and existing status rules.

Add cross-vendor read and write regression tests, including detail URLs and mutation endpoints.

### 6. Unify upload security

Inventory every upload mechanism before changing validators. Record field type, form/view entry point, accepted formats, size limits, filename handling, storage location, access path, and authorized readers.

Create or reuse a small validation approach where practical. It should address:

- allowed extension and actual content/MIME checks where feasible
- maximum size
- safe filename handling
- dangerous or executable formats
- authenticated and object-authorized uploaders
- private storage for clinical documents
- authorized download or streaming responses
- media retention/exposure implications

Do not break legitimate existing profile, blog, store, or consultation uploads without evidence. Keep public non-clinical media separate from private clinical media. Add tests for accepted uploads, rejected dangerous/oversized uploads, unauthorized upload attempts, and unauthorized downloads.

### 7. Fix debug media exposure at the cause

Determine exactly how sensitive files become reachable. Inspect settings, URL configuration, development helpers, storage configuration, and whether `DEBUG` changes route behavior.

Explain in the implementation notes:

- which files are exposed
- why they are exposed
- which settings/routes enable exposure
- whether the exposure is development-only or deployable
- the smallest fix that preserves local development usability while preventing accidental sensitive-media exposure

Do not blindly change `MEDIA_URL` or `DEBUG`. If a safe private-media delivery path is needed, require authentication and object authorization before serving the file. Add a regression test for the exposed path and the authorized path.

### 8. Add focused regression tests

Add tests in the project’s established test modules. Prefer Django request/client tests for URL and authorization behavior, plus model/service tests only where needed.

The minimum matrix is:

- unauthorized patient access to another patient’s clinical record
- unauthorized doctor access outside the permitted patient relationship
- cross-vendor order read and mutation attempts
- GET rejection for each converted state mutation
- authorized POST success for each converted state mutation
- CSRF rejection for state-changing requests where enabled by the test setup
- protected clinical-record and clinical-upload access
- upload validation for accepted and rejected files
- existing authorized patient, doctor, vendor, appointment, prescription, and vitals workflows

Tests must assert status, persistence, and side effects, not only redirects or template text. Use realistic model relationships from the existing migrations and avoid broad fixture changes.

### 9. Verify the checkpoint

Run, in the narrowest practical order:

1. Focused tests for the changed slice.
2. Relevant app test suites.
3. `python manage.py check`.
4. Migration status inspection, such as `python manage.py showmigrations`.
5. URL and template checks for changed routes/forms.
6. Existing appointment, prescription, vitals, and vendor workflow tests or smoke checks.

If a command fails, classify it as introduced regression, pre-existing failure, environment/dependency failure, or test defect. Do not hide failures or claim verification that did not run.

### 10. Update the enhancement log

Update `docs/HEALTHTECH_ENHANCEMENT_LOG.md` with a dated P0 checkpoint containing:

- issues found and root causes
- issues fixed and files changed
- models changed and migrations created, or explicitly none
- URLs/templates changed
- security improvements
- tests added and commands executed with results
- compatibility notes
- remaining P0 risks
- a clear statement that P1 has not started

Correct architecture documentation only when deeper inspection proves the existing statement inaccurate.

## Completion Gate

The skill is complete only when:

- every P0 finding is traced to concrete code and either fixed or documented with a blocker
- all state-changing GET paths are rejected or safely transitioned
- server-side clinical and vendor authorization covers reads and writes
- uploads and sensitive media have validated, authorized access paths
- focused regression tests exist and have been run
- Django checks and migration status have been inspected
- existing authorized workflows have been verified
- the enhancement log is updated
- no P1/P2/P3 feature work was introduced

## Final Report

Report these sections, in order:

1. P0 issues found
2. P0 issues fixed
3. Files changed
4. Models changed
5. Migrations created, if any
6. URLs and templates changed
7. Security improvements
8. Tests created
9. Tests executed and results
10. Existing functionality verified
11. Remaining P0 concerns
12. Recommendation for the next checkpoint: P1 Doctor Availability + Booking Integrity, only after explicit approval

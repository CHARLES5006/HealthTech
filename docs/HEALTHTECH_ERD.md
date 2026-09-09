# HealthTech Entity Relationship Diagram

**Source:** Current Django model definitions in `accounts`, `consultations`, `store`, `blog`, `payments`, and Django's built-in `auth.User`.

> This diagram reflects the current schema. It does not include proposed future availability rules, clinical form-builder entities, audit logs, inventory ledgers, or notification tables because those models do not currently exist.

```mermaid
erDiagram
    USER {
        int id PK
        string username
        string email
        boolean is_staff
        boolean is_superuser
        boolean is_active
    }

    PROFILE {
        int id PK
        int user_id FK UK
        string role
        text bio
        string phone_number
        text address
        string profile_picture
        datetime created_at
        datetime updated_at
    }

    SPECIALITY {
        int id PK
        string name UK
        text description
    }

    DOCTOR_PROFILE {
        int id PK
        int user_id FK UK
        int speciality_id FK NULL
        string license_number UK
        decimal consultation_fee
        boolean is_available
        int years_of_experience
        text bio
        string signature
    }

    APPOINTMENT {
        int id PK
        int patient_id FK
        int doctor_id FK
        date appointment_date
        time appointment_time
        text symptoms
        string status
        datetime created_at
    }

    APPOINTMENT_ATTACHMENT {
        int id PK
        int appointment_id FK
        string file
        datetime uploaded_at
    }

    PATIENT_VITAL {
        int id PK
        int patient_id FK
        int recorded_by_id FK NULL
        int appointment_id FK NULL
        string blood_group NULL
        int age NULL
        decimal weight_kg NULL
        decimal height_cm NULL
        string blood_pressure NULL
        decimal temperature_c NULL
        int heart_rate_bpm NULL
        datetime recorded_at
    }

    CONSULTATION_NOTE {
        int id PK
        int appointment_id FK UK
        string diagnosis
        text clinical_notes
        date follow_up_date NULL
        datetime created_at
    }

    PRESCRIPTION {
        int id PK
        int appointment_id FK UK
        int patient_id FK
        int doctor_id FK
        text general_instructions NULL
        datetime created_at
    }

    PRESCRIPTION_ITEM {
        int id PK
        int prescription_id FK
        string medication_name
        string dosage
        string frequency
        string duration
        int quantity
    }

    REFERRAL {
        int id PK
        int referring_doctor_id FK
        int target_doctor_id FK
        int patient_id FK
        text clinical_summary
        string status
        datetime created_at
    }

    STORE_CATEGORY {
        int id PK
        string name UK
        text description
    }

    MEDICATION_ITEM {
        int id PK
        int vendor_id FK NULL
        int category_id FK NULL
        string name
        string generic_name NULL
        string dosage
        decimal unit_price
        int stock_quantity
        boolean requires_prescription
        text description NULL
        string image NULL
        string image_2 NULL
        string image_3 NULL
        boolean is_active
        datetime created_at NULL
        datetime updated_at
    }

    STORE_ORDER {
        int id PK
        int patient_id FK
        int prescription_id FK NULL
        string status
        boolean stock_deducted
        decimal total_amount
        text delivery_address NULL
        text notes NULL
        datetime created_at NULL
        datetime updated_at
    }

    STORE_ORDER_ITEM {
        int id PK
        int order_id FK
        int medication_id FK
        int quantity
        decimal unit_price
    }

    BLOG_CATEGORY {
        int id PK
        string name UK
        string slug UK
    }

    POST {
        int id PK
        int category_id FK NULL
        int author_id FK
        string title
        text content
        string featured_image NULL
        string image_url NULL
        datetime created_at
        datetime updated_at
    }

    COMMENT {
        int id PK
        int post_id FK
        int author_id FK
        text body
        datetime created_at
    }

    SUBSCRIBER {
        int id PK
        string email UK
        boolean is_active
        datetime created_at
    }

    PAYMENT {
        int id PK
        int user_id FK
        int appointment_id FK UK NULL
        int order_id FK UK NULL
        string reference UK
        decimal amount
        string currency
        string status
        json gateway_response
        datetime created_at
        datetime updated_at
    }

    USER ||--|| PROFILE : has
    USER ||--o| DOCTOR_PROFILE : may_have
    SPECIALITY ||--o{ DOCTOR_PROFILE : classifies

    USER ||--o{ APPOINTMENT : books_as_patient
    DOCTOR_PROFILE ||--o{ APPOINTMENT : receives
    APPOINTMENT ||--o{ APPOINTMENT_ATTACHMENT : contains
    USER ||--o{ PATIENT_VITAL : has
    DOCTOR_PROFILE ||--o{ PATIENT_VITAL : records
    APPOINTMENT ||--o{ PATIENT_VITAL : may_contextualize
    APPOINTMENT ||--o| CONSULTATION_NOTE : has
    APPOINTMENT ||--o| PRESCRIPTION : produces
    USER ||--o{ PRESCRIPTION : receives
    DOCTOR_PROFILE ||--o{ PRESCRIPTION : issues
    PRESCRIPTION ||--o{ PRESCRIPTION_ITEM : contains

    DOCTOR_PROFILE ||--o{ REFERRAL : sends
    DOCTOR_PROFILE ||--o{ REFERRAL : receives
    USER ||--o{ REFERRAL : is_patient

    USER ||--o{ MEDICATION_ITEM : supplies_as_vendor
    STORE_CATEGORY ||--o{ MEDICATION_ITEM : groups
    USER ||--o{ STORE_ORDER : places
    PRESCRIPTION ||--o{ STORE_ORDER : may_fulfill
    STORE_ORDER ||--o{ STORE_ORDER_ITEM : contains
    MEDICATION_ITEM ||--o{ STORE_ORDER_ITEM : ordered_as

    BLOG_CATEGORY ||--o{ POST : categorizes
    USER ||--o{ POST : authors
    POST ||--o{ COMMENT : receives
    USER ||--o{ COMMENT : writes
    USER }o--o{ POST : likes

    USER ||--o{ PAYMENT : makes
    APPOINTMENT ||--o| PAYMENT : may_have
    STORE_ORDER ||--o| PAYMENT : may_have
```

## Relationship Notes

- `Profile.user` and `DoctorProfile.user` are one-to-one relationships with `User`.
- `Appointment` has one patient (`User`) and one doctor (`DoctorProfile`).
- Active appointment slots are constrained by doctor, date, and time for `PENDING`, `APPROVED`, and `IN_CONSULTATION` records.
- `ConsultationNote.appointment` and `Prescription.appointment` are one-to-one relationships.
- `PatientVital.appointment` and `PatientVital.recorded_by` are optional; historical vitals can exist without either relationship.
- `Referral` has two separate relationships to `DoctorProfile`: referring doctor and target doctor.
- `MedicationItem.vendor` is optional and points directly to `User`; vendor capability is currently role/profile based rather than a separate vendor model.
- `StoreOrder.prescription` is optional because an order may be prescription-based or direct.
- `StoreOrderItem.unit_price` stores the price snapshot used for that order line.
- `Post.likes` is a many-to-many relationship with `User`.
- `Payment` is required to target exactly one of `Appointment` or `StoreOrder`; the database check constraint is named `payment_has_exactly_one_target`.
- `Payment.appointment` and `Payment.order` are each one-to-one, so one target cannot have multiple payment records under the current schema.

## Current Schema Gaps Represented by the Diagram

These concepts are not currently modeled and would require future architecture work:

- Doctor recurring availability, working periods, breaks, holidays, leave, and generated slots.
- Clinical form definitions, versions, fields, responses, and conditional logic.
- Clinical audit/amendment history.
- In-app notification records and unread state.
- Inventory movement ledger and prescription refill history.
- Encounter/visit entity separate from `Appointment`.
- Separate vendor or organisation entity.
- Payment webhook event history, receipts, and payment history views.
- Queue/check-in/no-show entities.

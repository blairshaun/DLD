# DialysisLogDigitizer (DLD) – Phase 1 Data Model

**Version:** 1.0
**Last Updated:** December 2026
**Status:** Draft
**Related Documents:** technical_overview.md (v1.3), requirements.md (v0.1), user_stories.md (v1.1), invariants.md (v0.1), glossary.md (v1.2)

This is the Phase 1 database design for review. It follows the approved technical decisions and the rules in `invariants.md`.

---

## 1. Purpose

DLD needs one set of tables that can store three different paper logs, keep a submitted log unchanged, and still answer simple operational questions: who signed, were they trained, which site, and does this site need attention.

The design uses eight core tables. Anything that is true for every log (site, author, day, status, signature, audit) is a real column. Anything that differs between the Chlorine Log, the Daily Machine Disinfection Log, and the CWP Daily Water Log is structured JSON on the form template and on the submission.

---

## 2. Terms used here

| Term in the requirements | Where it lives |
|---|---|
| Site | `sites` row. The status badge is calculated from submissions (§8). |
| User, and the Technician / Supervisor / Administrator role | `users` row |
| Site assignment | `user_sites` row. Removing access sets an end time; the row stays. |
| Form type | `form_definitions` row |
| Chlorine Log | Form code `chlorine` |
| Total Chlorine Log | Training activity that gates checks and initials on the Chlorine Log |
| CWP Daily Water Log | Form code `cwp_water`, and the training activity of the same name |
| Daily Machine Disinfection Log | Form code `machine_disinfection`. No training activity. |
| Log record / form submission | `form_submissions` row |
| Amendment | A new `form_submissions` row that points at the original |
| Electronic signature or initials | `signatures` row |
| Training qualification | `training_records` row. A renewal is another row. |
| Validation override | Review fields inside the submission's validation JSON |
| Audit trail | `audit_logs` row |
| Equipment referenced by a log | A subject key on the submission, listed in the site's configuration |

Form codes match the ids already used by the application (`chlorine`, `machine_disinfection`, `cwp_water`).

---

## 3. Design choices

**One template, many submissions.** The three Phase 1 logs are three rows in `form_definitions`. A future paper log is a new definition and a new JSON payload. Existing submissions keep the payload they were saved with.

**Submitted readings stay put.** A correction is a new amendment row linked to the original. The original remains the record of what was first submitted (INV-02, INV-023). The one change allowed on a submitted reading is a supervisor's approve or reject decision on an override. That decision leaves the number, the limits, the reason, and the signature as they were. When a submitted amendment exists, site status follows the amendment. The original row stays in place for history and for its own PDF.

**History is additional rows.** Training renewals, re-signatures, ended site assignments, and audit entries each add a row. A qualification that expires stays on file, and a signature made while it was current stays valid (INV-019, FR-029).

**JSON is for form fields only.** Site, user, day, status, and the links between records are columns, so authorization and site status are ordinary queries. The JSON type is SQLAlchemy `JSON`, which PostgreSQL and SQLite both support.

**Site status is a query.** Normal, Attention Required, Action Required, and Insufficient Data are calculated from submissions (INV-021). Two boolean flags on each submission keep that query the same on SQLite and PostgreSQL.

**Integer ids.** Primary keys are integers. Every request checks the signed-in user, the role, and `user_sites` (FR-052, INV-015).

**Times are UTC. Days are local.** Timestamps are stored in UTC. `sites.timezone` (an IANA name such as `America/Chicago`) decides which calendar day a log belongs to and whether that day has ended. `log_date` is that operational day. `submitted_at` is when the user submitted, which may be a later day for a catch-up entry (INV-024).

**Deletes.** Users, sites, training rows, signatures, audit rows, and submitted or archived logs are not hard-deleted. An unsigned draft may be discarded; that discard is audited. Foreign keys use `ON DELETE RESTRICT` so a referenced parent cannot disappear out from under a log.

---

## 4. Entity-relationship diagram

```mermaid
erDiagram
    sites ||--o{ user_sites : "grants access"
    users ||--o{ user_sites : "is assigned"
    users ||--o{ user_sessions : "signs in"
    users ||--o{ training_records : "holds"
    form_definitions ||--o{ form_submissions : "structures"
    sites ||--o{ form_submissions : "originates"
    form_submissions ||--o{ form_submissions : "amends"
    form_submissions ||--o{ signatures : "carries"
    users ||--o{ signatures : "signs"
    training_records |o--o{ signatures : "supported by"
    users ||--o{ audit_logs : "performs"
    sites |o--o{ audit_logs : "scopes"
```

`user_sessions` is a supporting table for the 30-minute inactivity timeout. It is not one of the eight clinical tables.

Several columns also point at `users` and are omitted from the diagram so it stays readable: who created a submission, who submitted it, who recorded a training row, who assigned a site, and who performed an audit event.

---

## 5. Conventions

| Convention | Rule |
|---|---|
| Primary keys | Integer, named `id` |
| Timestamps | SQLAlchemy `DateTime(timezone=True)`, UTC. Column names end in `_at`. |
| Dates | SQLAlchemy `Date`. A qualification date or a log day has no time of day. |
| JSON | SQLAlchemy `JSON`. Objects and lists documented below. |
| PNG bytes | SQLAlchemy `LargeBinary`. Stored in the database so a PostgreSQL backup includes the signature image. |
| Booleans | SQLAlchemy `Boolean` |
| Strings | `String` for short codes and names, `Text` for reasons and free text |
| Roles | `technician`, `supervisor`, `administrator` |
| Form status | `draft`, `submitted`, `archived` |
| Enforcement | Check constraints and foreign keys in the database. Immutability triggers in Alembic for both PostgreSQL and SQLite. The same rules are enforced in the backend. The UI is not the control. |

---

## 6. Core tables

### 6.1 `sites`

A clinic or hospital location. The calculated status badge is not stored here.

| Column | Type | Constraints | Purpose |
|---|---|---|---|
| `id` | Integer | PK | |
| `code` | String | NOT NULL, UNIQUE | Stable site identifier (FR-038) |
| `name` | String | NOT NULL | Display name |
| `timezone` | String | NOT NULL | IANA timezone for the operational day |
| `active_from` | Date | NOT NULL | First day DLD expects logs. Earlier days are not "missed". |
| `is_active` | Boolean | NOT NULL, default true | Inactive sites keep their history and do not accept new drafts |
| `config` | JSON | NOT NULL, default `{}` | Required forms and equipment subjects. Shape below. |
| `created_at` | Timestamp | NOT NULL | |
| `updated_at` | Timestamp | NOT NULL | |

`config` shape:

```json
{
  "required_form_codes": ["chlorine", "machine_disinfection", "cwp_water"],
  "equipment": [
    {"key": "station-1", "name": "Station 1"}
  ]
}
```

If `required_form_codes` is omitted, every active daily form is required at that site. Equipment keys are the machines a disinfection log must cover. Promoting this list to an `equipment` table later does not require rewriting submissions: each log already stores the key it was about.

**Indexes:** unique on `code`.

### 6.2 `users`

One person, one account. Deactivating a user sets `is_active` to false. The row stays so past signatures still name a real account.

| Column | Type | Constraints | Purpose |
|---|---|---|---|
| `id` | Integer | PK | |
| `username` | String | NOT NULL, UNIQUE | Sign-in name |
| `display_name` | String | NOT NULL | Name shown on logs and PDFs going forward |
| `password_hash` | Text | NOT NULL | Argon2id hash, including its salt and parameters. Never a plaintext password. |
| `role` | String | NOT NULL, CHECK in (`technician`, `supervisor`, `administrator`) | One role in Phase 1 |
| `is_active` | Boolean | NOT NULL, default true | Inactive users cannot sign in |
| `failed_login_count` | Integer | NOT NULL, default 0 | Reset to 0 on a successful sign-in |
| `locked_until` | Timestamp | NULL | Account lockout end. NULL means not locked. |
| `created_at` | Timestamp | NOT NULL | |
| `updated_at` | Timestamp | NOT NULL | |

The number of failures that cause a lock, and how long the lock lasts, are application settings to confirm with IT. The columns are ready either way. Lockouts are also written to `audit_logs`.

Phase 1 stores one role per account. Signing logs and administering users are different accounts until a later change allows more than one role.

**Indexes:** unique on `username`.

### 6.3 `user_sites`

Which sites a user may access. A current row here is what grants access to that site (INV-015).

| Column | Type | Constraints | Purpose |
|---|---|---|---|
| `id` | Integer | PK | |
| `user_id` | Integer | NOT NULL, FK → `users.id` | |
| `site_id` | Integer | NOT NULL, FK → `sites.id` | |
| `assigned_by` | Integer | NOT NULL, FK → `users.id` | Administrator who granted access |
| `assigned_at` | Timestamp | NOT NULL | |
| `revoked_at` | Timestamp | NULL | Set when access ends. The row is kept. |
| `revoked_by` | Integer | NULL, FK → `users.id` | |

**Checks:** `revoked_at` is null, or `revoked_at` is on or after `assigned_at`. A revoked row has `revoked_by` set.

**Indexes:** unique (`user_id`, `site_id`) where `revoked_at` is null, so a person has one current assignment per site. Index on `site_id` for "who works here".

### 6.4 `training_records`

One row is one period of qualification for one person and one activity. Renewals and corrections insert a new row. The earlier row is kept and marked superseded. Dates on an existing row do not change (INV-019).

| Column | Type | Constraints | Purpose |
|---|---|---|---|
| `id` | Integer | PK | |
| `user_id` | Integer | NOT NULL, FK → `users.id` | The qualified person |
| `activity_code` | String | NOT NULL | `cwp_daily_water_log` or `total_chlorine_log` in Phase 1 |
| `activity_name` | String | NOT NULL | Name at the time it was recorded (`CWP Daily Water Log`, `Total Chlorine Log`) |
| `completed_on` | Date | NOT NULL | |
| `expires_on` | Date | NOT NULL | `completed_on + 365 days` for the two Phase 1 qualifications |
| `recorded_by` | Integer | NOT NULL, FK → `users.id` | Administrator who entered it |
| `recorded_at` | Timestamp | NOT NULL | |
| `supersedes_id` | Integer | NULL, FK → `training_records.id` | Previous row this one replaces, when it is a renewal or a correction |
| `note` | Text | NULL | Why a correction was entered. The audit log also records it. |
| `superseded_at` | Timestamp | NULL | Set on the old row when a newer row replaces it |

**Checks:** `expires_on` is after `completed_on`. A row does not supersede itself.

**Current qualification:** the row for that user and activity whose `superseded_at` is null. It authorizes a check or initial when `completed_on <= signing date < expires_on`.

**Allowed update:** set `superseded_at` only. No deletes.

**Indexes:** unique (`user_id`, `activity_code`) where `superseded_at` is null. Index (`user_id`, `activity_code`, `expires_on`) for the authorization check.

### 6.5 `form_definitions`

The template for a log type: structure, current limits, PDF template name, daily cadence, and the training gate. Submissions point at this row and also keep their own copy of the limits, so a later limit change does not rewrite old results (INV-06).

| Column | Type | Constraints | Purpose |
|---|---|---|---|
| `id` | Integer | PK | |
| `code` | String | NOT NULL, UNIQUE | `chlorine`, `machine_disinfection`, `cwp_water` |
| `name` | String | NOT NULL | Paper form name |
| `version` | Integer | NOT NULL, default 1 | Increments when the field schema or limits change |
| `cadence` | String | NOT NULL, CHECK = `daily` for Phase 1 | Used by the missed-log rule |
| `repeat_per` | String | NOT NULL, CHECK in (`site`, `equipment`) | One log per site per day, or one log per equipment subject per day |
| `template_name` | String | NOT NULL | WeasyPrint HTML template |
| `field_schema` | JSON | NOT NULL | Sections, fields, and which sections require a signature |
| `validation_limits` | JSON | NOT NULL | Current acceptable ranges, keyed by field |
| `training_activity_code` | String | NULL, UNIQUE | Null when the form has no training gate |
| `training_activity_name` | String | NULL | |
| `training_validity_days` | Integer | NULL | 365 for the two gated forms |
| `training_gated_action` | String | NULL | `checks_and_initials` in Phase 1 |
| `is_active` | Boolean | NOT NULL, default true | |
| `created_at` | Timestamp | NOT NULL | |
| `updated_at` | Timestamp | NOT NULL | |

**Checks:** the four training columns are all empty, or all set. `training_validity_days` is null or greater than 0.

**Limits and schema** are edited in place by an Administrator. The previous version number and the previous JSON are written to `audit_logs`. Drafts pick up the new limits the next time they are validated. Submitted rows keep `validation_limits_snapshot`.

`field_schema` describes sections (`key`, `label`, `requires_signature`) and fields (`key`, `label`, `section_key`, `data_type`, `required`, `unit`). `validation_limits` maps a field key to `{ "min": ..., "max": ... }`. Either bound may be omitted. The real fields and the clinical numbers come from the paper logs when the templates are built. They are data in this table, not new columns.

**Indexes:** unique on `code`. Unique on `training_activity_code`.

### 6.6 `form_submissions`

One saved log, or one amendment of a saved log. The row is the record. A PDF is a rendering of that row (INV-023).

| Column | Type | Constraints | Purpose |
|---|---|---|---|
| `id` | Integer | PK | |
| `site_id` | Integer | NOT NULL, FK → `sites.id` | Originating site. Never updated. |
| `form_definition_id` | Integer | NOT NULL, FK → `form_definitions.id` | |
| `definition_version` | Integer | NOT NULL | Template version this log was built from |
| `amends_submission_id` | Integer | NULL, FK → `form_submissions.id` | Set on an amendment. Points at the original, not at another amendment. |
| `amendment_reason` | Text | NULL | Required on an amendment. Non-empty. |
| `status` | String | NOT NULL | `draft`, `submitted`, or `archived` |
| `log_date` | Date | NOT NULL | Operational day the log covers |
| `subject_key` | String | NOT NULL, default `''` | Equipment key, or empty when the log covers the whole site |
| `data` | JSON | NOT NULL | Entered field values, keyed like `field_schema` |
| `validation_limits_snapshot` | JSON | NULL | Limits used for this record. Required once submitted. Frozen at submit. |
| `validation_results` | JSON | NULL | Per-field result and any override. Shape below. |
| `has_blocking_exception` | Boolean | NOT NULL, default false | Out of range, and the override is missing or rejected |
| `has_pending_override` | Boolean | NOT NULL, default false | Out of range, override waiting for supervisor review |
| `created_by` | Integer | NOT NULL, FK → `users.id` | |
| `created_at` | Timestamp | NOT NULL | |
| `updated_at` | Timestamp | NOT NULL | Changes while the row is a draft |
| `submitted_by` | Integer | NULL, FK → `users.id` | |
| `submitted_at` | Timestamp | NULL | |
| `archived_at` | Timestamp | NULL | Set when status becomes `archived`. Payload is not changed. |

**Checks:**

- `status` is `draft`, `submitted`, or `archived`.
- An amendment has both `amends_submission_id` and a non-empty `amendment_reason`. An original log has neither.
- `submitted` and `archived` rows have `submitted_by`, `submitted_at`, and `validation_limits_snapshot`.
- An `archived` row has `archived_at`.

**Status transitions (INV-01):** `draft` → `submitted` → `archived`. No backward transition. Archiving changes status and `archived_at` only (INV-02).

**After submit, the database trigger rejects every update except:**

1. `submitted` → `archived`, setting `archived_at`.
2. A supervisor review of a pending override: the review may set the override's `status`, `reviewed_by`, and `reviewed_at`, and recompute the two boolean flags. The measured value, the limits, the reason, the requester, and the signatures stay as submitted.

**Deletes:** allowed only for a `draft` that has no `signatures` rows. Once a signature exists, that draft stays until it is submitted (INV-08). Submitted and archived rows are kept (decision 7, NFR-013).

**One official log per slot:**

- Unique (`site_id`, `form_definition_id`, `log_date`, `subject_key`) where `amends_submission_id` is null and `status` is `submitted` or `archived`.
- Unique on the same columns where `amends_submission_id` is null and `status` is `draft`.
- Unique (`amends_submission_id`) where `status` is `draft` and `amends_submission_id` is not null, so an original has at most one amendment draft.

`subject_key` is an empty string for a site-level log. SQLite and PostgreSQL allow multiple nulls in a unique index, so the empty string is the value that means "the site". Forms with `repeat_per = site` use that empty string. Forms with `repeat_per = equipment` use an equipment key from `sites.config`. The application rejects the other combination.

A catch-up entry uses the `log_date` of the day being documented. Once that original row is submitted, the day is no longer missed. An amendment hangs off that original; it does not fill a day that was never submitted.

**Other indexes:** (`site_id`, `log_date`). Partial indexes on `site_id` where `has_pending_override` is true, and where `has_blocking_exception` is true, limited to `submitted` and `archived` rows, for the supervisor queue and the status badge.

**`validation_results` shape.** One entry per validated field:

| Key | Meaning |
|---|---|
| `value` | The value that was judged |
| `in_range` | Whether it sat inside the snapshotted limits |
| `override` | Null when the value is in range or no override was requested |

`override`, when present:

| Key | Meaning |
|---|---|
| `reason` | Non-empty text (INV-05). Frozen after submit. |
| `status` | `pending_review`, `approved`, or `rejected` |
| `requested_by` | User id. Frozen after submit. |
| `requested_at` | UTC timestamp. Frozen after submit. |
| `reviewed_by` | Supervisor user id. Null until review. |
| `reviewed_at` | UTC timestamp. Null until review. |

The two boolean flags are a cache of this JSON, written in the same transaction, so site status does not depend on database-specific JSON queries. The JSON remains the field-level detail.

A Technician may record the reason while the log is a draft. On submit, the override's `status` is `pending_review`. A Supervisor then sets it to `approved` or `rejected`. A Supervisor who enters the override may store it as `approved` immediately, with `reviewed_by` and `reviewed_at` filled in, because they are the reviewer. Either way the request and the decision are audited. Approval leaves `validation_limits` and the entered value unchanged (INV-04). A rejected override stays on that row. A corrected reading is an amendment, and site status then uses the amendment as the current reading.

### 6.7 `signatures`

The pen path, the picture, and the authorization facts at the moment of signing. A "Signed" section is one that has a row here (INV-09). The application writes the signature row and the section's signed state in one transaction.

| Column | Type | Constraints | Purpose |
|---|---|---|---|
| `id` | Integer | PK | |
| `form_submission_id` | Integer | NOT NULL, FK → `form_submissions.id` | |
| `user_id` | Integer | NOT NULL, FK → `users.id` | The authenticated user who signed (US-07) |
| `signer_display_name` | String | NOT NULL | Name copied at signing, so a later rename does not change the historical PDF |
| `kind` | String | NOT NULL, CHECK in (`signature`, `initials`) | |
| `section_key` | String | NOT NULL | Form section or individual entry (FR-016) |
| `signed_at` | Timestamp | NOT NULL | When the stroke was captured |
| `stroke_data` | JSON | NOT NULL | Vector geometry. Shape below. |
| `rendered_png` | LargeBinary | NOT NULL | PNG of the same signature, for the screen and the PDF |
| `image_media_type` | String | NOT NULL, default `image/png` | |
| `training_record_id` | Integer | NULL, FK → `training_records.id` | Qualification relied on. Null when the activity has no training gate. |
| `authorization_snapshot` | JSON | NOT NULL | Role, site, and training facts at signing (INV-07, FR-022) |
| `replaces_signature_id` | Integer | NULL, FK → `signatures.id` | Set only when a permitted re-sign adds a new row. The original row is unchanged (INV-08). |

**`stroke_data` shape:**

```json
{
  "format": "svg",
  "viewBox": "0 0 600 200",
  "strokes": ["M10 80 L40 40 L70 80"]
}
```

One representation is used everywhere: JSON holding SVG path data, plus the PNG. The PNG is what WeasyPrint places in the signature block. The strokes are what make a later reprint sharp.

**`authorization_snapshot` includes:** `role`, `site_id`, `training_required`, `activity_code`, `training_record_id`, `completed_on`, `expires_on`, and `training_valid`. For machine disinfection, `training_required` is false and the training fields are null.

**Checks:** a signature does not replace itself. `replaces_signature_id` is unique where it is not null, so a signature is succeeded at most once.

**Immutability:** no updates and no deletes, in the database and in the application.

**Indexes:** (`form_submission_id`, `section_key`). Index on (`user_id`, `signed_at`).

### 6.8 `audit_logs`

Append-only history of significant actions (INV-010). There is no update and no delete. This table has no foreign key from `entity_id`, because one audit table records many kinds of objects. `entity_type` plus `entity_id` identify the object. `actor_user_id` and `site_id` are real foreign keys and are null only when the event has no account or no site (a failed sign-in for an unknown username).

| Column | Type | Constraints | Purpose |
|---|---|---|---|
| `id` | Integer | PK | |
| `occurred_at` | Timestamp | NOT NULL | When the event happened |
| `recorded_at` | Timestamp | NOT NULL | When this row was written. Same as `occurred_at` unless those times differ (INV-024). |
| `actor_user_id` | Integer | NULL, FK → `users.id` | Who did it |
| `action` | String | NOT NULL | Dot-separated name, examples below |
| `entity_type` | String | NOT NULL | `site`, `user`, `user_site`, `training_record`, `form_definition`, `form_submission`, `signature`, `session` |
| `entity_id` | String | NOT NULL | Id of that row, stored as text |
| `site_id` | Integer | NULL, FK → `sites.id` | Set when the event belongs to a site |
| `details` | JSON | NOT NULL, default `{}` | What changed, the reason, and before/after values where there is a change |

**Actions used in Phase 1:**

| Area | Actions |
|---|---|
| Sign-in | `auth.login`, `auth.login_failed`, `auth.logout`, `auth.lockout` |
| Logs | `form.draft_saved`, `form.draft_discarded`, `form.submitted`, `form.archived`, `form.amended` |
| Exceptions | `override.requested`, `override.approved`, `override.rejected` |
| Signatures | `signature.captured`, `signature.resigned` |
| Training | `training.recorded`, `training.superseded` |
| Administration | `user.created`, `user.updated`, `site.created`, `site.updated`, `site.assignment_granted`, `site.assignment_revoked`, `validation_limits.changed` |

Supervisors can read audit rows for their assigned sites. Administrators can read the full log (decision 8). Neither role can change a row.

**Indexes:** (`site_id`, `occurred_at`), (`entity_type`, `entity_id`), (`actor_user_id`, `occurred_at`).

---

## 7. Supporting table: `user_sessions`

The approved session policy needs a server-side last-activity time. A cookie alone cannot enforce a 30-minute idle timeout, and it cannot be revoked on sign-out.

| Column | Type | Constraints | Purpose |
|---|---|---|---|
| `id` | Integer | PK | |
| `user_id` | Integer | NOT NULL, FK → `users.id` | |
| `token_hash` | String | NOT NULL, UNIQUE | Hash of the cookie secret. The raw secret is not stored. |
| `created_at` | Timestamp | NOT NULL | |
| `last_activity_at` | Timestamp | NOT NULL | Refreshed on each authenticated request |
| `revoked_at` | Timestamp | NULL | Set on sign-out or lockout |

A session is usable only when `revoked_at` is null and `last_activity_at` is within the last 30 minutes. The cookie is HTTP-only, Secure, and SameSite. This timeout applies to every session, so a shared clinic tablet signs the previous person out after it sits idle.

**Indexes:** unique on `token_hash`. Index on `user_id` where `revoked_at` is null.

Ended session rows may be purged on a schedule. They are not clinical records. Sign-in, sign-out, and lockout are already in `audit_logs`, which is not purged by that cleanup.

---

## 8. How the three Phase 1 forms use this schema

All three forms are `form_definitions` rows. None of them has its own table.

| Paper form | `code` | `repeat_per` | Training gate | What one official log means |
|---|---|---|---|---|
| Chlorine Log | `chlorine` | `site` | `total_chlorine_log`, displayed as Total Chlorine Log, 365 days, blocks checks and initials | One submitted log per site per `log_date` |
| Daily Machine Disinfection Log | `machine_disinfection` | `equipment` | None | One submitted log per site, per `log_date`, per equipment `subject_key` |
| CWP Daily Water Log | `cwp_water` | `site` | `cwp_daily_water_log`, displayed as CWP Daily Water Log, 365 days, blocks checks and initials | One submitted log per site per `log_date` |

The same path stores every form:

1. The definition names the sections, the required fields, the current limits, the WeasyPrint template, and any training gate.
2. A draft submission stores entered values in `data` and the latest judgment in `validation_results`.
3. On submit, the server copies the current limits into `validation_limits_snapshot` and checks required fields and required signatures. An amendment uses the same checks before it can be submitted.
4. Each signature row points at that submission and at the section key from the definition. When the definition has a training gate, every signature and initial on that form requires a current qualification for that activity. The check runs at sign time. The user can still type readings before they sign. Machine disinfection leaves the gate empty, so signing checks role and site only.
5. The PDF template for `template_name` reads the submission, the signature PNGs, and the validation snapshot. An amendment PDF also shows `amendment_reason` and the original submission it corrects. Rendering does not write back to the row.

A fourth log type repeats that path with a new `form_definitions` row. If a future activity is narrower than a whole form (for example acid mixing), add an activity-rule table then and keep `training_records.activity_code` as the link. Existing qualification rows keep their codes.

Site status reads these rows as follows. The first match wins. The full wording is in technical overview §4.9 and decision 10.

The **current reading** for a log is its latest submitted or archived amendment, when one exists, and the original submission otherwise. Drafts, including draft amendments, are skipped. A required day counts as submitted when the original row is `submitted` or `archived`.

| Status | What the query looks for |
|---|---|
| Action Required | A required day before today, from `active_from` onward, with no submitted or archived original for that form and subject. Or a current reading in that span with `has_blocking_exception`. |
| Attention Required | Today's required original is still unsubmitted. Or a current reading with `has_pending_override`. |
| Insufficient Data | The period has no submissions, and the two rows above did not match. A site that is open today and still owes today's log is Attention Required, including on its first day. |
| Normal | Every required original in the period is submitted or archived, and the current reading for each has both flags clear. An approved override is how an out-of-range reading reaches this state. |

---

## 9. How the invariants are held

| Invariant | What holds it |
|---|---|
| INV-01 Form status | `status` check constraint. Trigger allows only `draft` → `submitted` → `archived`. |
| INV-02 Submitted logs are immutable | Trigger blocks payload edits after submit. Amendments are new rows. Archive touches status only. Override review may record only the supervisor decision. |
| INV-03 Required fields and signatures | Backend checks `field_schema` and the presence of `signatures` rows before submit. The database cannot express "every form's required fields" as one check, because the fields differ by template. |
| INV-04 Limits always applied | Server validation writes `validation_results` for every limited field. An override does not change `validation_limits` or the snapshot. |
| INV-05 Override needs a reason | Backend rejects an empty reason. The reason is frozen at submit. |
| INV-06 Limit changes are controlled and historical | Only Administrators update `validation_limits`. The change is audited. The submission snapshot is what that log was judged against. |
| INV-07 Signature authenticity | `user_id`, `signed_at`, `section_key`, and `authorization_snapshot` are required. `training_record_id` links the qualification when one was required. |
| INV-08 Signature immutability | No update and no delete on `signatures`. A re-sign inserts a row with `replaces_signature_id`. |
| INV-09 Signed means a real signature | A section is signed only when a `signatures` row for that `section_key` is committed with the submission. |
| INV-010 Audit trail | `audit_logs` is insert-only and records the actor, both timestamps, the action, the object, and the change. |
| INV-011 No silent loss of saved work | A draft is a real row. The UI treats a failed save as failed. Unsent keystrokes are a client concern, not a table. |
| INV-012 PDF fidelity | PDFs are rendered from the submission, its snapshot, and its signature PNGs. Rendering has no write path to those rows. |
| INV-013 Authentication | Backend requires a live `user_sessions` row. Tables do not grant anonymous access. |
| INV-14 Roles | `users.role` check constraint. Backend permission checks use the Phase 1 role table in the technical overview. |
| INV-015 Site isolation | `form_submissions.site_id` is required and immutable. Log, status, and analytics queries include only current `user_sites` rows. Administrators' full audit review, granted in the role decision, reads `audit_logs` across sites. |
| INV-016 Combined authorization | Backend requires session, role, site assignment, and, when the definition has a gate, a current `training_records` row. |
| INV-017 through INV-020 Training | Gates live on the form definition. Machine disinfection leaves them null. Qualifications are append-only. The signature snapshot preserves the facts from signing time. |
| INV-021 Site status | No status column on `sites`. The badge is the query in §8. |
| INV-022 Analytics | Counts and filters read submissions and do not update them. Historical values remain in `data` and `validation_results`. |
| INV-023 Single source of truth | One submission row per official log. An amendment points at it and does not replace it. |
| INV-024 Timestamps | UTC timestamps, with `occurred_at` and `recorded_at` stored separately on audit rows. `log_date` is the site-local day. |

---

## 10. PostgreSQL and SQLite

The model targets both databases from day one.

- Types above are SQLAlchemy 2.0 types. Alembic migrations should use those portable types (`String`, `JSON`, `LargeBinary`, and the others listed). The same migration shape then runs on PostgreSQL and on SQLite.
- Enums are `String` columns with `CHECK` constraints, which both databases enforce.
- Partial unique indexes cover current site assignments, current training rows, one draft per log slot, one official log per slot, and one draft amendment per original. PostgreSQL and SQLite both support them. Boolean flags are stored as integers on SQLite, so partial indexes on those flags should be checked on both engines.
- Immutability triggers are written in the migration for each dialect. The backend checks the same rules so a mistake is caught even when a local database is missing a trigger.
- Signature images are `LargeBinary` (`bytea` on PostgreSQL, `BLOB` on SQLite), in the database, so a backup includes them.
- Daily automated backups apply to production PostgreSQL (decision 7). SQLite is for local development. Submitted rows are not hard-deleted in either environment. How long archives must be kept is a compliance decision made before launch; it does not add a column.

---

## 11. What lives outside these tables

| Item | Where it lives instead |
|---|---|
| A table per paper form | `form_definitions` plus JSON on the submission |
| Stored site status | Calculated. See §8. |
| Equipment inventory | `sites.config` and `form_submissions.subject_key` |
| Generated PDF files | Rendered on demand from the submission |
| Password reset tokens and lockout policy numbers | Lock state is on `users`. Thresholds are application settings. |
| External identity provider | Individual accounts are the Phase 1 decision |

---

**Document Owner:** Shaun Blair
**Next Step:** Review this model with stakeholders, then use it as the basis for the SQLAlchemy models and the API.

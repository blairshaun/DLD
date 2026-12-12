# DialysisLogDigitizer (DLD) – Technical Overview

**Version:** 1.3
**Last Updated:** December 2026
**Status:** Approved
**Related Documents:** requirements.md (v0.1), user_stories.md (v1.1), invariants.md (v0.1), glossary.md (v1.2), data_model.md (v1.0)

---

## 1. Purpose of This Document

This document provides a high-level technical overview of the DialysisLogDigitizer system.

It describes the approved architecture, technology choices, major components, and Phase 1 design decisions for the initial release.

The architecture must support secure digital log entry, validation, electronic signatures, auditability, multi-site access, training-based authorization, and reliable record storage.

The design should remain practical and maintainable while allowing future expansion without unnecessary complexity in the initial release.

The table shapes that follow from these decisions are specified in [data_model.md](data_model.md).

---

## 2. High-Level Architecture

DLD will be built as a web-based application optimized for tablets, using a three-tier architecture.

### Architecture Overview

```text
[ Tablet / Desktop Browser ]
              |
              v
[ Web Frontend ]
              |
              v
[ Python Backend API ]
              |
      +-------+-------+
      |       |       |
      v       v       v
[ Database ][ PDF ][ Audit ]
              |
              v
      [ Persistent Storage ]
```

### Main Layers

| Layer | Responsibility | Phase 1 Technology |
|---|---|---|
| Frontend | Tablet-optimized forms, navigation, validation feedback, signatures | Jinja2 + HTMX + lightweight CSS/JS |
| Backend API | Business logic, validation, authentication, authorization, PDF generation | Python / FastAPI |
| Database | Persistent storage of forms, users, sites, training records, and audit history | PostgreSQL in production; SQLite for local development |
| PDF Engine | Printable logs that match the paper forms | WeasyPrint HTML-to-PDF |
| Hosting | Centrally managed application deployment | Dockerized FastAPI + PostgreSQL behind HTTPS, on an organization-approved host |

### Architectural Principles

- The backend is the authoritative source for application rules and data.
- The database is the authoritative source for stored records.
- The frontend provides an accessible interface but cannot independently enforce security or authorization.
- Multi-site support must be incorporated into the initial data model.
- Training authorization must be checked by the backend for applicable activities.
- Historical records must remain traceable and protected from unauthorized modification.

---

## 3. Technology Stack (Phase 1)

### Backend

- **Language:** Python 3.12+
- **Framework:** FastAPI
- **Validation:** Pydantic
- **Authentication:** Individual accounts, Argon2 password hashes, HTTP-only secure session cookies. See §7 and decision 6.
- **PDF Generation:** WeasyPrint HTML-to-PDF.
- **ORM:** SQLAlchemy 2.0.
- **Database Migrations:** Alembic.

### Frontend

Tablet-optimized pages rendered by the server.

Approved approach:

- Jinja2 templates rendered by FastAPI.
- HTMX for partial updates (validation feedback, save draft, signature status) without a full page reload.
- Lightweight CSS and a small amount of JavaScript for touch input and signature capture.
- Client-side validation feedback, with authoritative server-side validation.

Phase 1 has no single-page application and no frontend build pipeline. An SPA can be reconsidered only if a later release has requirements that these pages cannot meet.

### Database

- **Production:** PostgreSQL.
- **Local Development:** SQLite.

Both use the same SQLAlchemy 2.0 model. Form-specific fields are structured JSON, so a new log type is new template data. The core tables are `sites`, `users`, `user_sites`, `training_records`, `form_definitions`, `form_submissions`, `signatures`, and `audit_logs`. Session state for the 30-minute inactivity timeout is a supporting `user_sessions` table. Column-level detail, constraints, and the entity-relationship diagram are in [data_model.md](data_model.md).

### Other

- **Version Control:** Git and GitHub.
- **Local development:** Python virtual environment and SQLite.
- **Production runtime:** Docker image running FastAPI, with PostgreSQL as a separate service.
- **Reverse Proxy:** Nginx, or the equivalent TLS terminator on the approved host.
- **Communication:** HTTPS for all application traffic.

---

## 4. Core System Components

### 4.1 Form Engine

- Renders the three initial digital forms:
  - Chlorine Log.
  - Daily Machine Disinfection Log.
  - CWP Daily Water Log.
- Maintains form state (`Draft` → `Submitted` → `Archived`).
- Supports saving incomplete forms.
- Enforces required fields before submission.
- Associates records with the appropriate site and form type.
- Supports future form additions through a new form definition and JSON fields, without a new table per log type.

### 4.2 Validation Service

- Applies real-time and server-side validation rules.
- Supports configurable acceptable ranges.
- Provides visual warnings for out-of-range values.
- Lets a user keep an out-of-range value only with a documented reason (INV-05).
- A Technician's override waits for a Supervisor to approve or reject it. A Supervisor may record an override that is approved when it is written. The measured value and the acceptable limits stay as recorded (INV-04, INV-06). The request and the decision are both audited.
- Records the limits and the result that applied when the log was evaluated, and keeps them on the submitted record.
- Restricts validation-limit changes to Administrators and writes those changes to the audit log.

Server-side validation is authoritative. Client-side validation exists to improve the user experience and provide immediate feedback.

### 4.3 Signature Service

- Captures electronic signatures and initials through touch input in the browser.
- Stores the pen path as stroke vector data (SVG geometry in JSON) and a rendered PNG of the same signature.
- Links every signature to the authenticated user id, the capture timestamp, and the form section or entry it belongs to (INV-07).
- Stores the role, site, and training qualification that were in effect at signing, so a later training expiration does not rewrite history (FR-022, INV-019).
- Verifies applicable role, site, and training authorization before accepting a signature.
- Preserves the original signature if a later re-sign is allowed. Re-signing adds a new signature row and is audited (INV-08).

### 4.4 PDF Generation Service

- Converts a stored form record into a printable PDF with WeasyPrint.
- Uses one HTML template per form, laid out to match the paper log's sections, tables, and signature blocks.
- Templates are refined by printing them and comparing the print to the real paper log.
- Includes entered data, the rendered signature images, timestamps, validation information, and documented overrides.
- Identifies the applicable site and form record.
- Generates the PDF from stored data. Generation does not modify the underlying record (INV-012). An amendment has its own PDF and identifies the original submission it corrects.

### 4.5 Audit Service

- Records significant application actions.
- Identifies the user, action, timestamp, and affected record.
- Tracks form changes, submissions, overrides, signatures, amendments, training changes, and administrative actions.
- Protects audit history from modification or deletion (INV-010).
- Supports review of historical activity. Supervisors review audit history for their assigned sites. Administrators can review the full audit log.

### 4.6 Authentication and Authorization

- Individual accounts, one per person.
- Roles: Technician, Supervisor, and Administrator. Permissions are enforced on the backend (INV-14).
- Site assignments are checked on every site-specific request, separately from role (INV-015, INV-016).
- Training authorization is checked when a restricted check or initial is performed.

Phase 1 permissions:

| Role | What this role may do |
|---|---|
| Technician | Draft, submit, and sign logs for assigned sites. May record an override reason on an out-of-range reading. |
| Supervisor | Everything a Technician may do, plus override review, amendments, and site analytics. May review training status for users at assigned sites. |
| Administrator | Manage users, sites, training records, and validation limits. Review the full audit log. |

Opening logs, site status, and analytics requires a current site assignment for every role (INV-015). Administrators also review the full audit log across sites. Recording and replacing training qualifications is an Administrator action. Supervisors can review training status for users at assigned sites. The training gates in §4.8 apply on top of role and site.

Phase 1 stores one role on the account. A person who must both sign logs and administer users will need two accounts until a later change allows more than one role. That split should be confirmed in review.

### 4.7 Site Management

- Maintains distinct site identities, including a unique site code (FR-038).
- Associates users, equipment subjects, forms, and records with their sites.
- Supports users assigned to multiple sites.
- Enforces site-level access restrictions.
- Supports future expansion to additional clinics and hospital locations.
- Stores each site's timezone so "today" and "missed" are judged on the clinic's operational day. Event timestamps themselves are stored in UTC (INV-024).

### 4.8 Training and Qualification Service

- Stores training records for individual users.
- Tracks training activity, completion date, and expiration date.
- Treats a renewal as a new row. The previous qualification stays in place (INV-019).
- Decides whether training is current at the moment of a check or initial.
- Records training changes in the audit trail.
- Keeps the activity rules on the form definition so a new log does not inherit another log's training requirement (INV-017, INV-020).

Approved Phase 1 rules:

| Activity | Qualification | Validity | Effect when missing or expired |
|---|---|---|---|
| CWP Daily Water Log checks and initials | CWP Daily Water Log | 365 days from the completion date | Checks and initials are blocked |
| Total Chlorine Log checks and initials | Total Chlorine Log | 365 days from the completion date | Checks and initials are blocked |
| Daily Machine Disinfection Log | None | None | No training restriction |

The Chlorine Log is the form. Total Chlorine Log is the qualification that gates checks and initials on that form. Those names match the glossary and the training policy in the requirements. A qualification is current from the completion date up to, and not including, the expiration date (`completed_on + 365 days`).

### 4.9 Site Status and Analytics

Site status is calculated from stored logs. The badge is an operational overview and is not a clinical safety determination (INV-021, FR-068).

The badge uses the first matching rule, in this order, for the site's operational days from the site's start date through the current day in the site's timezone:

1. **Action Required.** A required daily log for a day that has already ended was never submitted (missed), or a submitted reading is outside its limits and the override is missing or was rejected.
2. **Attention Required.** A required log for the current operational day is not yet submitted (overdue today), or an override is waiting for supervisor review.
3. **Insufficient Data.** The period has no logs yet, and rules 1 and 2 do not apply (for example the site has not started, or no daily logs are required yet).
4. **Normal.** Every required log in the period is submitted, and every reading is inside its limits or covered by an approved override.

An out-of-range reading that is waiting for supervisor review is Attention Required, because that review queue is its own condition. It becomes Normal only when the supervisor approves the override. A rejected override, or an out-of-range reading with no override, is Action Required. Readings are taken from the latest submitted amendment when one exists, and from the original submission otherwise. The original submission is what shows that the required log was filed. A saved draft, including a draft amendment, does not count as a submitted log.

Initial analytics for Supervisors and Administrators, for their assigned sites, filtered by site, date range, and form type:

- Completed log counts.
- Missing or overdue logs.
- Validation warnings and out-of-range measurements.
- Validation overrides.

Analytics read stored records and do not change them (INV-022). Advanced reporting, predictive analysis, and automated recommendations are outside the initial release scope.

---

## 5. Key Design Decisions

| Decision | Choice | Reason |
|---|---|---|
| Primary Language | Python | Maintainability, rapid development, and strong ecosystem |
| Backend Framework | FastAPI | Simple, well-supported, and easy to test |
| API Style | REST | Straightforward communication between frontend and backend |
| Frontend | Jinja2 + HTMX + lightweight CSS/JS | Tablet forms without an SPA build pipeline |
| Production Database | PostgreSQL | Reliable relational storage and multi-site support |
| Development Database | SQLite | Simple local development and testing |
| Schema | Eight core tables plus JSON field payloads | New log types do not require a table redesign |
| ORM | SQLAlchemy 2.0 | One model for PostgreSQL and SQLite |
| Database Migrations | Alembic | Controlled schema changes, including immutability triggers |
| Signature Capture | Browser touch input | No special hardware |
| Signature Storage | Stroke vectors (SVG/JSON) and a rendered PNG | Sharp reprint plus a stable image, tied to user, time, and section |
| PDF | WeasyPrint HTML-to-PDF | Templates follow the paper sections, tables, and signature blocks |
| Validation | Client-side and server-side | Immediate feedback with authoritative backend enforcement |
| Authorization | Role + site + training | Each check is independent |
| Sessions | HTTP-only secure cookies, 30-minute inactivity timeout | Shared clinic tablets do not stay signed in |
| Retention | Daily PostgreSQL backups; archive submitted logs | Submitted logs are not hard-deleted |
| Audit | Append-only audit log | Traceability and accountability |

The approved wording for each decision is in §10.

---

## 6. Data Flow (Happy Path)

1. User opens DLD through a supported browser.
2. User signs in to an individual account. The server sets an HTTP-only secure session cookie.
3. Backend verifies the user's role and site assignments.
4. User selects an available form for the current site.
5. User enters information into the digital form. Drafts are saved as rows so a refresh does not drop saved work.
6. Frontend provides immediate validation feedback. The server is authoritative.
7. Backend validates data against the limits on the form definition.
8. For Chlorine Log and CWP Daily Water Log checks and initials, the backend requires a current 365-day qualification. Machine disinfection has no training gate.
9. User applies the required electronic signature or initials. The server stores the stroke data, the PNG, the user id, the time, and the section.
10. Backend verifies required fields, signatures, and authorization.
11. Form is submitted and locked. Ordinary edits stop. A supervisor amendment is a new linked record.
12. Database stores the record, the limits snapshot, and the validation results.
13. Audit service records the submission and related actions.
14. User can generate, download, or print the PDF. Printing uses the stored record.
15. Authorized users can review historical records and the audit information their role allows.

A session that has been idle for 30 minutes is no longer valid. The next request must sign in again.

---

## 7. Security Considerations (Phase 1)

- All application traffic uses HTTPS, including access over public Wi-Fi.
- Every protected action requires an authenticated session (INV-013).
- Each person has an individual account. Passwords are stored as Argon2 hashes (Argon2id). The plaintext password is not stored.
- Session cookies are HTTP-only and Secure, with SameSite set so the browser will not attach them to cross-site requests.
- The server tracks last activity. Idle sessions end after 30 minutes so a shared clinic tablet does not keep the previous user signed in.
- Failed sign-in attempts are rate limited and can lock the account. Lockouts and sign-in failures are audited.
- Role, site assignment, and training are enforced by the backend on every applicable request.
- Audit records, submitted logs, signatures, and training history are protected against modification and deletion, with the narrow supervisor review update described in the data model.
- Application inputs are validated. Queries go through SQLAlchemy. Templates escape output. State-changing requests are protected against CSRF.
- Database credentials and application secrets are not stored in source control.
- Production PostgreSQL is backed up daily. Submitted logs are archived and are not hard-deleted.
- Production hosting follows organizational IT and security policy. The host must be approved by the organization.

The account lockout threshold and the lockout duration are application settings to confirm with organizational IT before launch. The 30-minute inactivity timeout is already decided.

---

## 8. Deployment Approach

### 8.1 Deployment and Accessibility Principle

DLD must be designed for convenient, reliable access in the actual clinical work environment. The application should minimize installation, configuration, and maintenance requirements for end users.

Centralized hosting and browser-based access are preferred so authorized staff can access DLD from supported tablets and computers without installing a separate application.

Deployment decisions must prioritize:

- Accessibility: Staff can easily access DLD through an approved browser and network.
- Availability: The application is reliably accessible during normal clinic operations.
- Security: Access is protected through HTTPS, authentication, authorization, and organizational security controls.
- Maintainability: Updates and routine maintenance can be performed centrally without requiring individual device installations.
- Compatibility: Deployment supports the organization's network, devices, and IT/security requirements.

Public Wi-Fi access may be supported where permitted, but actual accessibility depends on hosting configuration, network restrictions, firewall rules, and organizational approval.

### 8.2 Development Environment

- Local development using Python and a virtual environment.
- SQLite for local development and tests.
- GitHub for source control.
- Local testing through a development web server.

### 8.3 Production Environment

- Dockerized FastAPI application.
- PostgreSQL database, with a daily automated backup.
- HTTPS terminated at Nginx or the approved host's equivalent.
- Persistent database storage. Submitted logs are retained and are not hard-deleted.
- Centralized application monitoring and error logging.
- An organization-approved host. Production does not go live on an unapproved network or account.

The length of time archived logs must be kept is confirmed with clinic compliance before launch. The retention mechanism (archive, no hard delete of submitted logs) is already decided.

### 8.4 Network Access

DLD should be accessible through authorized clinic networks and approved internet-connected networks, including public Wi-Fi where organizational security policies permit.

---

## 9. Future Technical Considerations

The following capabilities are outside the initial release scope:

- Offline-first / Progressive Web App (PWA) capability.
- A single-page application and frontend build pipeline.
- An external identity provider, if organizational IT later requires one.
- Integration with hospital EMR systems.
- Advanced reporting and predictive analytics.
- Automated recommendations.
- Automated equipment communication or data collection.
- Native mobile applications.
- Hardware-based signature devices.
- A managed equipment inventory table. Phase 1 stores equipment subjects in site configuration and on each log. Promote them to their own table when clinics need a maintained inventory.

### Extensibility Note

The architecture should support future expansion without unnecessary changes to the core application.

Potential future additions include:

- Acute / Hospital Portable RO logs.
- Additional equipment-specific water treatment or disinfection logs.
- Additional dialysis machine operational and maintenance logs.
- Acid mixing training and related logs.
- Additional training categories and activity-specific authorization rules.
- Additional clinics, hospitals, and operational sites.

New form definitions and training requirements should be introduced through controlled configuration and application changes.

---

## 10. Phase 1 Decisions

The following decisions are approved for Phase 1. They replace the open technical questions previously listed in this section.

| # | Topic | Approved decision |
|---|---|---|
| 1 | Frontend | Jinja2 + HTMX + lightweight CSS/JS. No SPA build pipeline. |
| 2 | PDF layout fidelity | WeasyPrint HTML-to-PDF templates matching the paper sections, tables, and signature blocks. Refine the templates against test prints of the real paper logs. |
| 3 | Signature storage | Store stroke vector data (SVG/JSON) and a rendered PNG. Link each signature to the authenticated user id, the timestamp, and the form section. |
| 4 | Database schema | Normalized core tables: `sites`, `users`, `user_sites`, `training_records`, `form_definitions`, `form_submissions`, `signatures`, `audit_logs`. Form-specific fields are structured JSON so future log types do not require schema rewrites. See [data_model.md](data_model.md). |
| 5 | Hosting and IT approval | Local development uses SQLite. Production is a Dockerized FastAPI application and PostgreSQL behind HTTPS, on an organization-approved host. |
| 6 | Authentication and sessions | Individual accounts, Argon2 password hashing, HTTP-only secure session cookies, login-attempt rate limiting and lockout, and a 30-minute inactivity timeout for shared clinic tablets. |
| 7 | Backup, retention, and recovery | Daily automated PostgreSQL backups. Archive-only retention: never hard-delete a submitted log. The exact retention period is confirmed with clinic compliance before launch. |
| 8 | Role permissions | Technician: draft, submit, and sign logs for assigned sites. Supervisor: Technician abilities, plus override review, amendments, and site analytics. Administrator: users, sites, training records, validation limits, and the full audit log. |
| 9 | Training categories and expiration | Configurable activity rules. Phase 1 starts with two annual (365-day) qualifications, `CWP Daily Water Log` and `Total Chlorine Log`, which block checks and initials when missing or expired. `Daily Machine Disinfection Log` has no training restriction. |
| 10 | Site status rules | **Action Required:** an out-of-range reading without an approved override, or a missed required daily log. **Attention Required:** a log overdue today, or an override awaiting supervisor review. **Insufficient Data:** no logs yet for the period. **Normal:** all required logs are submitted and in range. The evaluation order in §4.9 is how these four rules are applied together. |

Two items stay with clinic or IT stakeholders and do not change the architecture:

- How long archived logs must be kept (clinic compliance), before launch.
- The failed-login threshold and lockout duration (organizational IT), before launch.

---

**Document Owner:** Shaun Blair
**Next Step:** Review the Phase 1 data model with stakeholders, confirm the retention period with clinic compliance, then proceed to API design.

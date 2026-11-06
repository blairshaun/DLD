# DialysisLogDigitizer (DLD) – Technical Overview

**Version:** 1.2
**Last Updated:** November 2026
**Status:** Draft
**Related Documents:** requirements.md (v0.3), user_stories.md (v1.1), invariants.md (v1.1), glossary.md (v1.2)

---

## 1. Purpose of This Document

This document provides a high-level technical overview of the DialysisLogDigitizer system.

It describes the recommended architecture, technology choices, major components, and key design decisions for the initial release.

The architecture must support secure digital log entry, validation, electronic signatures, auditability, multi-site access, training-based authorization, and reliable record storage.

The design should remain practical and maintainable while allowing future expansion without unnecessary complexity in the initial release.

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

| Layer | Responsibility | Recommended Technology |
|---|---|---|
| Frontend | Tablet-optimized forms, navigation, validation feedback, signatures | HTML, CSS, JavaScript, Jinja2 / HTMX |
| Backend API | Business logic, validation, authentication, authorization, PDF generation | Python / FastAPI |
| Database | Persistent storage of forms, users, sites, training records, and audit history | PostgreSQL; SQLite for local development |
| PDF Engine | Generate printable representations of completed logs | WeasyPrint or ReportLab |
| Hosting | Centrally managed application deployment | Organization-approved hosting environment |

### Architectural Principles

- The backend is the authoritative source for application rules and data.
- The database is the authoritative source for stored records.
- The frontend provides an accessible interface but cannot independently enforce security or authorization.
- Multi-site support must be incorporated into the initial data model.
- Training authorization must be checked by the backend for applicable activities.
- Historical records must remain traceable and protected from unauthorized modification.

---

## 3. Recommended Technology Stack (Phase 1)

### Backend

- **Language:** Python 3.12+
- **Framework:** FastAPI
- **Validation:** Pydantic
- **Authentication:** Secure session-based authentication or an approved identity provider.
- **PDF Generation:** WeasyPrint (preferred for HTML-to-PDF) or ReportLab.
- **ORM:** SQLAlchemy 2.0.
- **Database Migrations:** Alembic.

### Frontend

Responsive web application optimized for tablet use.

Recommended initial approach:

- HTML templates rendered by the backend using Jinja2.
- CSS for responsive layouts and touch-friendly controls.
- Lightweight JavaScript or HTMX for interactive behavior.
- Client-side validation feedback supported by authoritative server-side validation.

A full single-page application (SPA) is not necessary for the initial release unless future requirements justify the additional complexity.

### Database

- **Production:** PostgreSQL.
- **Local Development:** SQLite.

The database design must support multiple sites, users, equipment, forms, training qualifications, signatures, and audit records.

### Other

- **Version Control:** Git and GitHub.
- **Development Environment:** Python virtual environment and VS Code.
- **Containerization:** Docker may be used to simplify deployment.
- **Reverse Proxy:** Nginx or an equivalent production web server.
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
- Supports future form additions without requiring a complete redesign of the application.

### 4.2 Validation Service

- Applies real-time and server-side validation rules.
- Supports configurable acceptable ranges.
- Provides visual warnings for out-of-range values.
- Supports documented validation overrides where permitted.
- Records the applicable validation limits and results associated with submitted records.
- Prevents unauthorized changes to validation configuration.

Server-side validation is authoritative. Client-side validation exists to improve the user experience and provide immediate feedback.

### 4.3 Signature Service

- Captures electronic signatures and initials through supported browser input.
- Associates signatures with authenticated users, timestamps, and specific form sections or entries.
- Verifies applicable role, site, and training authorization before accepting signatures.
- Preserves original signatures and supports authorized re-signing only where permitted.
- Maintains signature history and audit information.

### 4.4 PDF Generation Service

- Converts completed form records into printable PDFs.
- Closely replicates the original paper form layouts.
- Includes entered data, signatures, timestamps, validation information, and documented overrides.
- Identifies the applicable site and form record.
- Generates PDFs from stored records without modifying the underlying data.

### 4.5 Audit Service

- Records significant application actions.
- Identifies the user, action, timestamp, and affected record.
- Tracks form changes, submissions, overrides, signatures, amendments, training changes, and administrative actions.
- Protects audit history from unauthorized modification.
- Supports review of historical activity.

### 4.6 Authentication and Authorization

- Provides individual user authentication.
- Supports Technician, Supervisor, and Administrator roles.
- Enforces permissions on the backend.
- Checks user site assignments before granting access to site-specific records.
- Separates role permissions from site access and activity-specific training authorization.

### 4.7 Site Management

- Maintains distinct site identities.
- Associates users, equipment, forms, and records with their applicable sites.
- Supports users assigned to multiple sites.
- Enforces site-level access restrictions.
- Supports future expansion to additional clinics and hospital locations.

### 4.8 Training and Qualification Service

- Stores training records associated with individual users.
- Tracks training category or subject, completion date, and expiration date.
- Determines whether a user has current training for a specific activity.
- Supports training renewals while preserving historical qualification records.
- Records training changes in the audit trail.

Initial training restrictions:

| Activity | Current Requirement |
|---|---|
| CWP Daily Water Log checks and initials | Annual training required |
| Total Chlorine Log checks and initials | Annual training required |
| Daily Machine Disinfection Log | No training restriction currently defined |

Training requirements must be configurable by activity so additional company policies can be introduced later without redesigning the authorization system.

### 4.9 Site Status and Analytics

Provides basic operational information derived from stored records.

Initial capabilities include:

- Completed log counts.
- Missing or overdue logs.
- Validation warnings and out-of-range measurements.
- Validation overrides.
- Site status indicators:
  - Normal.
  - Attention Required.
  - Action Required.
  - Insufficient Data.

Analytics and site status must reflect actual stored information and respect user site permissions.

Advanced reporting, predictive analysis, and automated recommendations are outside the initial release scope.

---

## 5. Key Design Decisions

| Decision | Choice | Reason |
|---|---|---|
| Primary Language | Python | Maintainability, rapid development, and strong ecosystem |
| Backend Framework | FastAPI | Simple, well-supported, and easy to test |
| API Style | REST | Straightforward communication between frontend and backend |
| Frontend Approach | Server-rendered templates with progressive enhancement | Simplicity, reliability, and reduced development complexity |
| Production Database | PostgreSQL | Reliable relational storage and multi-site support |
| Development Database | SQLite | Simple local development and testing |
| ORM | SQLAlchemy 2.0 | Structured database interaction |
| Database Migrations | Alembic | Controlled database schema changes |
| Signature Capture | Browser-based electronic signature / initials | No special hardware required |
| PDF Approach | HTML → PDF (WeasyPrint preferred) | Easier visual consistency with web forms |
| Validation | Client-side and server-side | Immediate feedback with authoritative backend enforcement |
| Authorization | Role + Site + Training | Ensures users are authorized for the specific action |
| Audit | Centralized audit service | Traceability and accountability |

---

## 6. Data Flow (Happy Path)

1. User opens DLD through a supported browser.
2. User authenticates with individual credentials.
3. Backend verifies the user's role and site assignments.
4. User selects an available form.
5. User enters information into the digital form.
6. Frontend provides immediate validation feedback.
7. Backend validates submitted data against applicable rules.
8. For restricted activities, backend verifies current training authorization.
9. User applies required electronic signatures or initials.
10. Backend verifies all submission requirements.
11. Form is submitted and locked against ordinary editing.
12. Database stores the completed record and associated information.
13. Audit service records the submission and relevant actions.
14. User can generate, download, or print the completed PDF.
15. Authorized users can review historical records and applicable audit information.

---

## 7. Security Considerations (Phase 1)

- All application traffic must use HTTPS.
- Authentication is required for access to protected records.
- Each user must have an individual account.
- Passwords must be stored using appropriate secure password hashing.
- Role-based permissions must be enforced by the backend.
- Site-level access restrictions must be enforced on every applicable request.
- Training authorization must be verified for restricted activities.
- Audit records must be protected against unauthorized modification.
- Application inputs must be validated and safely handled.
- Protection against common web vulnerabilities, including CSRF, XSS, and SQL injection.
- Database credentials and application secrets must not be stored in source control.
- Database backups and recovery procedures must be considered before production deployment.
- Production hosting and access must follow applicable organizational IT and security policies.

---

## 8. Deployment Approach (Recommended)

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
- SQLite for initial development and testing.
- GitHub for source control.
- Local testing through a development web server.

Docker may be introduced when it provides a practical benefit to development or deployment.

### 8.3 Production Environment

Recommended deployment components:

- Centrally hosted FastAPI application.
- PostgreSQL database.
- HTTPS through an approved reverse proxy or equivalent.
- Secure persistent storage and database backups.
- Centralized application monitoring and error logging.
- Hosting environment approved by the organization.

### 8.4 Network Access

DLD should be accessible through authorized clinic networks and approved internet-connected networks, including public Wi-Fi where organizational security policies permit.

---

## 9. Future Technical Considerations

The following capabilities are outside the initial release scope:

- Offline-first / Progressive Web App (PWA) capability.
- Integration with hospital EMR systems.
- Advanced reporting and predictive analytics.
- Automated recommendations.
- Automated equipment communication or data collection.
- Native mobile applications.
- Hardware-based signature devices.

### Extensibility Note

The architecture should support future expansion without unnecessary changes to the core application.

Potential future additions include:

- Acute / Hospital Portable RO logs.
- Additional equipment-specific water treatment or disinfection logs.
- Additional dialysis machine operational and maintenance logs.
- Acid mixing training and related logs.
- Additional training categories and activity-specific authorization rules.
- Additional clinics, hospitals, and operational sites.

New form definitions and training requirements should be introduced through controlled configuration and application changes rather than requiring the core architecture to be rebuilt.

---

## 10. Open Technical Questions

The following decisions require further review before detailed implementation:

- Final frontend approach: Jinja2 with HTMX or another lightweight option.
- Exact PDF layout fidelity requirements based on the original paper forms.
- Signature storage format: image, vector, or structured data.
- Final database schema and relationships.
- Hosting environment and organizational IT approval.
- Authentication method and password/session policies.
- Backup, retention, and recovery requirements.
- Detailed permissions for each role.
- Exact training categories, expiration rules, and authorization mappings.
- Site status calculation rules and thresholds.

---

**Document Owner:** Shaun Blair  
**Next Step:** Review with stakeholders, then proceed to detailed data model and API design.
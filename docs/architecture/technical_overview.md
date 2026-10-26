# DialysisLogDigitizer (DLD) – Technical Overview

**Version:** 1.0  
**Last Updated:** October 2026  
**Status:** Draft  
**Related Documents:** requirements.md, user_stories.md, invariants.md, glossary.md

---

## 1. Purpose of This Document

This document provides a high-level technical overview of the DialysisLogDigitizer system.  
It describes the recommended architecture, technology choices, major components, and key design decisions for Phase 1.

---

## 2. High-Level Architecture

DLD will be built as a **web-based application** optimized for tablets, using a classic three-tier architecture:

[ Tablet Browser ]
[ Web Frontend ]
[ Python Backend API ]
[ Database ]

### Main Layers

| Layer              | Responsibility                                      | Recommended Technology      |
|--------------------|-----------------------------------------------------|-----------------------------|
| Frontend           | Tablet-optimized forms, validation feedback, signatures | HTML/CSS/JS (or lightweight framework) |
| Backend API        | Business logic, validation, authentication, PDF generation | **Python (FastAPI)**       |
| Database           | Persistent storage of forms, users, audit logs      | PostgreSQL (or SQLite for early development) |
| PDF Engine         | Generate printable PDFs                             | WeasyPrint or ReportLab    |

---

## 3. Recommended Technology Stack (Phase 1)

### Backend
- **Language:** Python 3.12+
- **Framework:** FastAPI
- **Validation:** Pydantic
- **Authentication:** JWT or Session-based authentication
- **PDF Generation:** WeasyPrint (preferred for HTML-to-PDF) or ReportLab
- **ORM:** SQLAlchemy 2.0 + Alembic (for migrations)

### Frontend
- Responsive web application optimized for tablets
- Options (to be decided):
  - Server-rendered templates (Jinja2 + HTMX) — simplest
  - Lightweight modern approach (e.g., Alpine.js + HTMX)
  - Full SPA only if complexity requires it

### Database
- **Primary choice:** PostgreSQL
- **Development alternative:** SQLite

### Other
- Containerization: Docker (recommended)
- Reverse proxy: Nginx (for production)

---

## 4. Core System Components

### 4.1 Form Engine
- Renders the three digital forms
- Handles dynamic field rendering
- Manages form state (`Draft` → `Submitted`)

### 4.2 Validation Service
- Applies real-time and server-side validation rules
- Supports configurable acceptable ranges
- Handles validation overrides with required reasons

### 4.3 Signature Service
- Captures electronic signatures / initials (touch input)
- Stores signature data + metadata (user, timestamp, section)
- Enforces signature invariants

### 4.4 PDF Generation Service
- Converts completed form data into a professional PDF
- Aims to closely match the original paper layout
- Includes data, signatures, timestamps, and validation status

### 4.5 Audit Service
- Records all significant actions
- Supports traceability and regulatory needs

### 4.6 Authentication & Authorization
- User login
- Role-based access control (Technician, Supervisor, Admin)

---

## 5. Key Design Decisions

| Decision                        | Choice                          | Reason |
|--------------------------------|----------------------------------|------|
| Primary Language               | Python                          | Rapid development, strong ecosystem, good PDF libraries |
| API Style                      | REST (FastAPI)                  | Simple, well-supported, easy to test |
| Form Rendering                 | Server-side + progressive enhancement | Faster development and better reliability on tablets |
| Signature Capture              | Canvas-based touch signature    | No special hardware required |
| PDF Approach                   | HTML → PDF (WeasyPrint)         | Easier to maintain visual consistency with web forms |
| Validation                     | Both client-side + server-side  | Good UX + strong data integrity |

---

## 6. Data Flow (Happy Path)

1. User logs in on tablet
2. Selects a form type (Chlorine / Disinfection / CWP)
3. Fills in fields → real-time validation feedback
4. Applies electronic signatures/initials where required
5. Submits the form
6. Backend validates, locks the form, and writes audit entries
7. User can generate and download/print the PDF

---

## 7. Security Considerations (Phase 1)

- All traffic over HTTPS
- Authentication required for every request
- Role-based access control enforced on the backend
- Passwords hashed using strong algorithms
- Audit logging of sensitive actions
- Protection against common web vulnerabilities (CSRF, XSS, SQL injection)

---

## 8. Deployment Approach (Recommended)

- **Development:** Local Docker Compose (API + Database)
- **Production:** 
  - Containerized FastAPI application
  - PostgreSQL
  - Nginx as reverse proxy
  - Deployed on a simple Linux server or cloud instance

---

## 9. Future Technical Considerations (Out of Scope for Phase 1)

The following items are explicitly **out of scope** for Phase 1:

- Offline / PWA capability
- Integration with hospital EMR systems
- Advanced reporting and analytics
- Multi-facility support
- Mobile native apps (if web approach proves insufficient)

### Extensibility Note (Design Goal)
Although new form types are out of scope for Phase 1, the system **should be designed** to make the addition of future log forms relatively straightforward.  

Examples of potential future forms include:
- Acute / Hospital Portable RO logs
- Other equipment-specific water treatment or disinfection logs
- Additional dialysis machine or CWP-related checklists

The architecture should support adding new form definitions with minimal changes to the core validation, signature, PDF, and audit engines.

---

## 10. Open Technical Questions

- Final frontend approach (pure server-rendered vs HTMX vs light SPA)
- Exact PDF layout fidelity requirements
- Signature storage format (image, vector, or structured data)
- Hosting environment preferences

---

**Document Owner:** [Your Name]  
**Next Step:** Review with stakeholders → proceed to detailed data model and API design
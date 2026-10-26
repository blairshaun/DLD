# DialysisLogDigitizer (DLD) – Requirements Specification

**Version:** 0.1  
**Last Updated:** October 2026  
**Status:** Draft  
**Primary Language:** Python

---

## 1. Project Overview

DialysisLogDigitizer (DLD) is a system that converts three critical paper-based dialysis and water treatment log sheets into secure, validated digital forms optimized for tablet use on-site.

### Core Purpose
Digitize the following paper forms:
1. Chlorine Log
2. Daily Machine Disinfection Log
3. CWP (Central Water Purification) Daily Water Log

Staff will complete these forms on tablets with:
- Real-time validation against acceptable limits
- Electronic signatures / initials
- Generation of printable and archivable PDF versions

---

## 2. Goals

- Eliminate paper-based logging for the three target forms
- Reduce transcription errors through real-time validation
- Provide auditable electronic records with e-signatures
- Generate regulatory-ready PDF outputs
- Deliver a practical, maintainable system using Python

---

## 3. Scope

### In Scope (Phase 1)
- Digital data entry forms for the three logs listed above
- Real-time field validation against defined acceptable ranges
- Capture of electronic signatures / initials
- PDF generation of completed logs
- Basic user authentication and role-based access
- Data storage of completed logs
- Tablet-optimized responsive interface

### Out of Scope (Phase 1)
- Integration with existing EMR / hospital systems
- Offline-first / progressive web app (PWA) mode
- Advanced analytics or reporting dashboards
- Multi-facility / multi-clinic support
- Hardware signature pads (software signature only)

---

## 4. Functional Requirements

### 4.1 Form Management
- FR-01: System shall provide digital versions of the three paper forms
- FR-02: Each form shall closely mirror the layout and fields of the original paper sheet
- FR-03: Users shall be able to create, edit (while incomplete), and submit forms
- FR-04: Submitted forms shall be locked from further editing (except by authorized roles)

### 4.2 Validation
- FR-05: System shall perform real-time validation of numeric fields against configurable acceptable ranges
- FR-06: Out-of-range values shall be clearly highlighted with visual indicators and warning messages
- FR-07: Users shall be able to override validation warnings with a documented reason (audit trail required)
- FR-08: Required fields must be completed before submission is allowed

### 4.3 Electronic Signatures
- FR-09: System shall capture electronic signatures or initials for relevant sections
- FR-10: Signature capture shall support touch input on tablets
- FR-11: Each signature shall record the user, timestamp, and related form section
- FR-12: Signed sections shall be visually indicated as complete

### 4.4 PDF Generation
- FR-13: System shall generate a printable PDF of any completed form
- FR-14: PDF shall closely resemble the original paper form layout
- FR-15: PDF shall include all entered data, signatures, timestamps, and validation status
- FR-16: Users shall be able to download or print the PDF directly from the tablet

### 4.5 Data & Access
- FR-17: System shall securely store all submitted forms and associated metadata
- FR-18: Basic authentication (username/password or similar) is required
- FR-19: Role-based access control (at minimum: Technician, Supervisor, Admin)
- FR-20: Audit log of key actions (create, edit, submit, override, signature) shall be maintained

---

## 5. Non-Functional Requirements

### 5.1 Usability
- NFR-01: Interface must be fully usable on tablets (primary target devices)
- NFR-02: Forms should be completable with minimal training
- NFR-03: Touch-friendly controls and large input targets

### 5.2 Performance
- NFR-04: Form validation feedback must appear within 500ms
- NFR-05: PDF generation should complete in under 5 seconds for a typical form

### 5.3 Reliability & Security
- NFR-06: Data must not be lost on accidental browser refresh or temporary network interruption
- NFR-07: All data transmission shall use HTTPS
- NFR-08: Sensitive data (patient-related if any, signatures) shall be protected at rest

### 5.4 Maintainability
- NFR-09: Solution shall be primarily written in Python
- NFR-10: Codebase should follow modern Python best practices and be well-documented
- NFR-11: Configuration of validation limits should be externalized (not hard-coded)

---

## 6. Technical Preferences

- **Backend:** Python (FastAPI preferred, Django acceptable)
- **Frontend:** Modern responsive web technology suitable for tablets
- **Database:** PostgreSQL or SQLite (depending on deployment scale)
- **PDF Generation:** Python library (e.g., WeasyPrint, ReportLab, or similar)
- **Authentication:** Simple session or JWT-based authentication

---

## 7. Success Criteria (Phase 1)

- All three forms can be fully completed on a tablet
- Real-time validation works correctly against defined limits
- Electronic signatures can be captured and stored
- High-quality printable PDFs can be generated
- System is usable by clinical staff with minimal training
- Core functionality is stable and data is securely stored

---

## 8. Assumptions

- Users will primarily access the system via tablets on the clinic network
- Acceptable limits for each field will be provided by the clinical team
- Original paper forms will be supplied as reference for layout and fields
- No integration with external hospital systems is required in Phase 1

---

**Document Owner:** Shaun Blair
**Reviewers:** Clinical stakeholders + Development team
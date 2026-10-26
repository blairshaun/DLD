# DialysisLogDigitizer (DLD) – User Stories

**Version:** 1.0  
**Last Updated:** October 2026  
**Related Documents:** requirements.md (v0.1), glossary.md (v1.0)  
**Status:** Draft

---

## Epic 1: Digital Form Entry

### US-01: Access Digital Forms
**As a** Technician  
**I want** to see a list of available digital log forms  
**So that** I can select the correct form to complete

**Acceptance Criteria:**
- System displays the three core forms: Chlorine Log, Daily Machine Disinfection Log, and CWP Daily Water Log
- Forms are clearly named and easy to identify

---

### US-02: Complete a Digital Form
**As a** Technician  
**I want** to fill out a digital version of a paper log form on a tablet  
**So that** I no longer need to use paper

**Acceptance Criteria:**
- All fields from the original paper form are present
- Form is optimized for tablet use (touch-friendly)
- I can save progress and return later if needed

---

### US-03: Submit a Completed Form
**As a** Technician  
**I want** to submit a fully completed form  
**So that** it becomes an official record

**Acceptance Criteria:**
- Submit button is only enabled when all required fields are completed
- Once submitted, the form is locked from further editing
- Confirmation is shown after successful submission

---

## Epic 2: Real-time Validation

### US-04: Receive Real-time Validation Feedback
**As a** Technician  
**I want** to be warned immediately when I enter a value outside the acceptable range  
**So that** I can correct mistakes before submitting

**Acceptance Criteria:**
- Validation occurs as soon as I leave a field or on entry
- Out-of-range values are clearly highlighted (e.g., red border + message)
- Acceptable range is visible or easily accessible

---

### US-05: Override a Validation Warning
**As a** Technician or Supervisor  
**I want** to override a validation warning when necessary  
**So that** I can still submit the form with a documented reason

**Acceptance Criteria:**
- Override requires entering a reason
- Override action is recorded in the audit trail
- Overridden fields remain visually distinct

---

## Epic 3: Electronic Signatures

### US-06: Capture Electronic Signature / Initials
**As a** Technician  
**I want** to sign or initial sections of the form electronically  
**So that** I can authorize the recorded data without paper

**Acceptance Criteria:**
- Signature/initials can be captured via touch on the tablet
- Each signature records the user, date, and time
- Signed sections are clearly marked as complete

---

### US-07: View Signature Status
**As a** Technician or Supervisor  
**I want** to easily see which sections of a form have been signed  
**So that** I know what still needs to be completed

**Acceptance Criteria:**
- Signed sections display a visual indicator (e.g., checkmark or “Signed” label)
- Unsigned required sections prevent final submission

---

## Epic 4: PDF Generation & Records

### US-08: Generate a Printable PDF
**As a** Technician or Supervisor  
**I want** to generate a PDF of a completed form  
**So that** I can print it or save it for regulatory records

**Acceptance Criteria:**
- PDF closely matches the layout of the original paper form
- PDF includes all data, signatures, timestamps, and validation status
- PDF can be downloaded or printed directly from the tablet

---

### US-09: View Previously Submitted Forms
**As a** Technician or Supervisor  
**I want** to view a list of previously submitted forms  
**So that** I can review historical records or reprint PDFs

**Acceptance Criteria:**
- List shows form type, date, submitted by, and status
- User can open a form and generate its PDF again

---

## Epic 5: Access & Security

### US-10: Log In to the System
**As a** User  
**I want** to log in with my credentials  
**So that** only authorized staff can access the system

**Acceptance Criteria:**
- Secure login is required before accessing any forms
- Session remains active during normal use on the tablet

---

### US-11: Role-Based Permissions
**As a** Supervisor or Admin  
**I want** different users to have different levels of access  
**So that** staff only see and do what is appropriate for their role

**Acceptance Criteria:**
- Roles supported in Phase 1: Technician, Supervisor, Admin
- Permissions are enforced (e.g., only certain roles can override or configure limits)

---

## Notes

- Priority for Phase 1: US-01 to US-08 and US-10
- US-09 and US-11 are important but can be refined after core form functionality is working
- Additional user stories will be added as the project progresses

---

**Document Owner:** Shaun Blair
**Next Review:** After stakeholder feedback
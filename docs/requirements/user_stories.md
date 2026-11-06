# DialysisLogDigitizer (DLD) – User Stories

**Version:** 1.1  
**Last Updated:** November 2026  
**Related Documents:** requirements.md (v0.3), glossary.md (v1.2)  
**Status:** Draft

This document describes the primary user interactions and expected system behavior for the initial DialysisLogDigitizer (DLD) release.

---

## Epic 1: Digital Form Entry

### US-01: Access Digital Forms

**As a** Technician  
**I want** to see a list of available digital log forms  
**So that** I can select the correct form to complete.

**Acceptance Criteria:**
- System displays the three core forms:
  - Chlorine Log
  - Daily Machine Disinfection Log
  - CWP Daily Water Log
- Forms are clearly named and easy to identify.
- Users can only access forms associated with sites they are authorized to access.

---

### US-02: Complete a Digital Form

**As a** Technician  
**I want** to fill out a digital version of a paper log form on a tablet  
**So that** I no longer need to use paper.

**Acceptance Criteria:**
- All applicable fields from the original paper form are present.
- Form is optimized for tablet use with touch-friendly controls.
- I can save progress and return later if needed.
- Incomplete forms remain editable by authorized users.
- Form entries are associated with the appropriate site and date.
- Required fields are clearly identified.

---

### US-03: Submit a Completed Form

**As a** Technician  
**I want** to submit a fully completed form  
**So that** it becomes an official record.

**Acceptance Criteria:**
- Submission is only permitted when all required fields and signatures are complete.
- Once submitted, the form is locked against ordinary editing.
- Confirmation is shown after successful submission.
- Submission records the authenticated user and submission timestamp.
- Any permitted correction or amendment to a submitted form follows authorized procedures and is recorded in the audit trail.

---

## Epic 2: Real-Time Validation

### US-04: Receive Real-Time Validation Feedback

**As a** Technician  
**I want** to be warned immediately when I enter a value outside the acceptable range  
**So that** I can identify potential entry errors before submitting.

**Acceptance Criteria:**
- Validation occurs as soon as I leave a field or on entry.
- Out-of-range values are clearly highlighted with a visual indicator and warning message.
- The applicable acceptable range is visible or easily accessible.
- Acceptable ranges are configurable by authorized personnel.
- Validation results are retained with the associated log record.

---

### US-05: Override a Validation Warning

**As a** Technician or Supervisor with appropriate authorization  
**I want** to override a validation warning when necessary  
**So that** an out-of-range value can be recorded with an explanation.

**Acceptance Criteria:**
- Override requires entering a reason.
- Override action is recorded in the audit trail.
- The record identifies the user, timestamp, affected field, original value, and reason.
- Overridden fields remain visually distinct.
- Override permissions are enforced according to assigned roles and authorization rules.

---

## Epic 3: Electronic Signatures

### US-06: Capture Electronic Signature / Initials

**As a** Technician  
**I want** to sign or initial sections of the form electronically  
**So that** I can authorize or confirm recorded data without paper.

**Acceptance Criteria:**
- Signature or initials can be captured through touch input on a tablet.
- Each signature records the authenticated user, date, and time.
- The signature is associated with the applicable form section or entry.
- Signed sections are clearly marked as complete.
- The system verifies applicable role, site, and training authorization before accepting the signature.

---

### US-07: View Signature Status

**As a** Technician or Supervisor  
**I want** to easily see which sections of a form have been signed  
**So that** I know what still needs to be completed.

**Acceptance Criteria:**
- Signed sections display a visual indicator, such as a checkmark or "Signed" label.
- Unsigned required sections prevent final submission.
- Signature information identifies the person who signed and when.
- Users cannot sign on behalf of another authenticated user.

---

## Epic 4: PDF Generation and Records

### US-08: Generate a Printable PDF

**As a** Technician or Supervisor  
**I want** to generate a PDF of a completed form  
**So that** I can print it or retain it for regulatory records.

**Acceptance Criteria:**
- PDF closely matches the layout of the original paper form.
- PDF includes all recorded data, signatures, timestamps, and applicable validation information.
- PDF can be downloaded or printed from a supported device.
- PDF identifies the applicable site and form record.
- Previously submitted records can be regenerated as PDFs without modifying the original record.

---

### US-09: View Previously Submitted Forms

**As a** Technician or Supervisor  
**I want** to view previously submitted forms  
**So that** I can review historical records or regenerate PDFs.

**Acceptance Criteria:**
- List displays form type, date, site, submitted by, and record status.
- Users can only view records from sites they are authorized to access.
- Users can open a submitted form and generate its PDF again.
- Submitted records remain protected from ordinary editing.
- Authorized corrections and amendments remain traceable to the original record.

---

## Epic 5: Access and Security

### US-10: Log In to the System

**As a** User  
**I want** to log in with my individual credentials  
**So that** only authenticated and authorized staff can access the system.

**Acceptance Criteria:**
- Authentication is required before accessing protected forms and records.
- Each user has an individual account.
- User actions are associated with the authenticated account.
- Session management protects access during normal use.
- Application communication uses HTTPS.

---

### US-11: Role-Based Permissions

**As a** Supervisor or Administrator  
**I want** different users to have different levels of access  
**So that** staff only access and perform actions appropriate to their responsibilities.

**Acceptance Criteria:**
- Initial roles include Technician, Supervisor, and Administrator.
- Permissions are enforced according to assigned roles.
- Restricted actions, such as validation overrides and system configuration, require appropriate authorization.
- Administrative actions are recorded in the audit trail.
- Role permissions do not independently grant access to sites or activities for which the user is not authorized.

---

### US-12: Access Assigned Sites

**As a** User  
**I want** access limited to my assigned clinic or hospital sites  
**So that** I can work with the appropriate site records without accessing unauthorized locations.

**Acceptance Criteria:**
- A user can be assigned to one or more sites.
- Users can only access records and equipment associated with authorized sites.
- Site assignments are managed by authorized administrators.
- Changes to site assignments are recorded in the audit trail.
- Site access is enforced throughout the application, including form entry, record review, and PDF generation.

---

## Epic 6: Training and Activity Authorization

### US-13: Record Required Training

**As a** Supervisor or Administrator  
**I want** to record staff training completion and expiration dates  
**So that** the system can determine whether staff are currently authorized to perform applicable activities.

**Acceptance Criteria:**
- Training records are associated with individual users.
- Each training record includes its training category or subject, completion date, and expiration date.
- Training records can be reviewed by authorized personnel.
- Training creation and changes are recorded in the audit trail.
- Training history is retained when a qualification is renewed or updated.

---

### US-14: Enforce Training-Based Authorization

**As a** Supervisor  
**I want** DLD to verify required training before allowing applicable log checks and initials  
**So that** staff cannot perform restricted activities without current training.

**Acceptance Criteria:**
- Training authorization is checked for the specific activity being performed.
- Under the current company policy, annual training is required for:
  - CWP Daily Water Log checks and initials.
  - Total Chlorine Log checks and initials.
- A user without current applicable training cannot perform or initial those checks.
- Missing, expired, or invalid training prevents authorization.
- Daily Machine Disinfection Log activities are not subject to this training restriction under the current policy.
- Training requirements can be extended to additional activities as company policies change.
- Training restrictions do not automatically apply to unrelated forms or activities.

---

### US-15: Maintain Training Renewal and History

**As a** Supervisor or Administrator  
**I want** training renewals and previous qualifications retained  
**So that** the system can establish whether a user was authorized when historical log entries were completed.

**Acceptance Criteria:**
- Renewed training creates an updated qualification record.
- Previous training records are retained.
- Expired training prevents future authorization for applicable activities.
- Expiration does not retroactively invalidate properly authorized historical signatures or entries.
- Authorized personnel can review current and historical training status.

---

## Epic 7: Site Status and Management Analytics

### US-16: View Site Operational Status

**As a** Supervisor or Administrator  
**I want** to see an overall status indicator for my assigned site  
**So that** I can quickly identify missing logs, overdue records, and unresolved exceptions.

**Acceptance Criteria:**
- Site status is derived from actual stored log and validation data.
- Initial status levels include:
  - Normal
  - Attention Required
  - Action Required
  - Insufficient Data
- Each status is represented by a visual indicator and descriptive label.
- Users can access relevant records and details behind the status.
- Status indicators provide operational information and are not clinical safety determinations.

---

### US-17: Review Basic Management Analytics

**As a** Supervisor or Administrator  
**I want** to review basic operational information from completed and stored logs  
**So that** I can monitor documentation completion and identify recurring issues.

**Acceptance Criteria:**
- Initial analytics include:
  - Completed log counts.
  - Overdue or missing logs.
  - Validation warnings and out-of-range measurements.
  - Validation overrides.
- Information can be filtered by site, date, and form type.
- Historical measurement data is retained in a structured format to support future trend analysis.
- Analytics are derived from actual stored records.
- Advanced analytics, predictive analysis, and automated recommendations are outside the initial release scope.

---

## Epic 8: Audit and Record Accountability

### US-18: Review Audit History

**As a** Supervisor or Administrator  
**I want** to review the history of important actions performed in DLD  
**So that** I can establish who performed an action and when it occurred.

**Acceptance Criteria:**
- Audit history records important actions, including:
  - Form creation and edits.
  - Form submission.
  - Electronic signatures.
  - Validation overrides.
  - Authorized corrections and amendments.
  - Training record changes.
  - User and site assignment changes.
  - Administrative configuration changes.
- Each audit entry identifies the user and timestamp.
- Audit records are protected from unauthorized modification.
- Authorized personnel can review relevant audit history.

---

## MVP Priority and Implementation Notes

The following capabilities are essential to the MVP:

1. Digital form entry and submission (US-01 through US-03).
2. Real-time validation and documented overrides (US-04 and US-05).
3. Electronic signatures and authorization checks (US-06 and US-07).
4. PDF generation and historical record access (US-08 and US-09).
5. Authentication, roles, and site access (US-10 through US-12).
6. Training records and activity-specific authorization (US-13 through US-15).
7. Basic site status and management analytics (US-16 and US-17).
8. Audit history and accountability (US-18).

Implementation should proceed incrementally. The underlying data model and authorization architecture should support these capabilities, even when individual features are implemented in later development steps.

---

## Notes and Future Expansion

- Additional log forms may be introduced after the initial three forms.
- Additional training categories and activity restrictions may be introduced as company policies evolve (e.g., acid mixing training and related logs).
- Multi-site support is part of the initial architecture.
- Advanced analytics, predictive capabilities, automated recommendations, and external system integrations remain outside the initial release scope.
- Requirements and user stories may be refined following stakeholder feedback.

---

**Document Owner:** Shaun Blair  
**Next Review:** After stakeholder feedback
# DialysisLogDigitizer (DLD) – Invariants

**Version:** 1.0  
**Last Updated:** October 2026  
**Related Documents:** requirements.md, glossary.md, user_stories.md  
**Status:** Draft

Invariants are rules that must **always** be true in the system.  
These are non-negotiable constraints that the software must enforce at all times.

---

## 1. Form State Invariants

**INV-01: Form Status Consistency**  
A form must always be in exactly one of the following states:  
`Draft` → `Submitted` → `Archived`  
A form cannot move backwards (e.g., from Submitted back to Draft).

**INV-02: Submitted Forms Are Immutable**  
Once a form has been submitted, its data fields and signatures cannot be modified by any user (except through a controlled administrative correction process that creates a new version and full audit trail).

**INV-03: Required Fields Before Submission**  
A form cannot be submitted unless all required fields are completed and all required signatures/initials have been captured.

---

## 2. Validation Invariants

**INV-04: Validation Rules Are Always Applied**  
Every numeric field that has defined acceptable limits must be validated against those limits.  
Validation cannot be bypassed except through an explicit, recorded override.

**INV-05: Override Requires Justification**  
Any value that falls outside the acceptable range and is accepted must have a non-empty override reason recorded.  
An override without a reason is not allowed.

**INV-06: Validation Limits Are Configurable but Controlled**  
Acceptable ranges can only be changed by users with the Admin role.  
All changes to validation limits must be recorded in the audit trail.

---

## 3. Signature Invariants

**INV-07: Signature Authenticity**  
Every electronic signature or set of initials must be permanently linked to:  
- The authenticated user who created it  
- The exact date and time it was captured  
- The specific form and section it belongs to  

**INV-08: Signature Immutability**  
Once a signature has been applied to a section, it cannot be altered or deleted.  
A new signature may only be added if the business process explicitly allows re-signing (and must be fully audited).

**INV-09: Signed Section Integrity**  
A section marked as “Signed” must contain a valid signature record.  
It is not possible to have a “Signed” status without an associated signature.

---

## 4. Data & Audit Invariants

**INV-10: Complete Audit Trail**  
Every significant action (create, edit, submit, override, signature, limit change, login) must generate an audit log entry containing:  
- Who performed the action  
- When it occurred  
- What changed (where applicable)

**INV-11: No Silent Data Loss**  
The system must never lose form data due to browser refresh, temporary network interruption, or normal application errors without warning the user.

**INV-12: PDF Fidelity**  
A generated PDF must accurately reflect the exact state of the form at the time of generation, including all data, signatures, timestamps, validation status, and overrides.

---

## 5. Security & Access Invariants

**INV-13: Authentication Required**  
No form data can be viewed, created, edited, or submitted without a successfully authenticated user session.

**INV-14: Role-Based Enforcement**  
A user can only perform actions permitted by their assigned role (Technician, Supervisor, or Admin).  
Permission checks must be enforced on every request.

---

## 6. System-Wide Invariants

**INV-15: Single Source of Truth**  
There is only one authoritative version of any given form record in the system.  
PDFs are generated views of that record, not independent sources of data.

**INV-16: Timestamp Accuracy**  
All timestamps recorded by the system (form creation, submission, signatures, audit entries) must use a consistent and reliable time source.

---

**Notes:**
- These invariants must be protected both in the backend business logic and, where appropriate, in the database (constraints, triggers, or application-level guards).
- Any future feature that would violate one of these invariants requires an explicit decision to modify or remove the invariant, with stakeholder approval.

**Document Owner:** Shaun Blair
**Review Status:** Pending
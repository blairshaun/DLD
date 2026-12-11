# DialysisLogDigitizer (DLD) – Invariants

**Version:** 0.1  
**Last Updated:** November 2026  
**Status:** Draft  
**Related Documents:** 
- requirements.md (v0.1)
- glossary.md (v0.1)
- user_stories.md (v0.1)   

Invariants are rules that must **always** be true in the system.

These are non-negotiable constraints that the software must enforce at all times. They protect data integrity, security, authorization, and the reliability of DLD records.

---

## 1. Form State Invariants

### INV-01: Form Status Consistency

A form must always be in exactly one of the following states:

`Draft` → `Submitted` → `Archived`

- A form cannot move backwards (e.g., from Submitted back to Draft).
- A form cannot be submitted unless all submission requirements are satisfied.
- Status transitions must follow authorized application procedures.

**INV-02: Submitted Forms Are Immutable**

Once a form has been submitted, its original data fields and signatures cannot be modified by any user.

- An authorized correction or amendment must create a traceable record associated with the original submission.
- The original submitted record must remain preserved.
- Corrections and amendments must be recorded in the audit trail.
- Archiving must not modify the original submitted data.

**INV-03: Required Fields Before Submission**

A form cannot be submitted unless all required fields are completed and all required signatures or initials have been captured.

- Required fields must be validated before submission.
- Required signatures must be valid and associated with the appropriate form sections or entries.
- Applicable authorization requirements must be satisfied.

---

## 2. Validation Invariants

**INV-04: Validation Rules Are Always Applied**

Every numeric field that has defined acceptable limits must be validated against those limits.

- Validation cannot be bypassed except through an explicit, recorded override where permitted.
- An override does not change the original acceptable limits.
- Validation results must remain associated with the applicable form record.

**INV-05: Override Requires Justification**

Any value outside its acceptable range that is accepted through an override must have a non-empty reason recorded.

An override without a reason is not allowed.

**INV-06: Validation Limits Are Configurable but Controlled**

Acceptable ranges can only be changed by users with the appropriate administrative authorization.

- All changes to validation limits must be recorded in the audit trail.
- Changes must not silently alter the historical validation results of previously submitted records.
- The applicable limits used when a record was evaluated must remain identifiable.

---

## 3. Signature Invariants

**INV-07: Signature Authenticity**

Every electronic signature or set of initials must be permanently linked to:

- The authenticated user who created it.
- The exact date and time it was captured.
- The specific form and section or entry it belongs to.
- The applicable authorization status at the time of signing.

**INV-08: Signature Immutability**

Once a signature has been applied to a section, it cannot be altered or deleted through ordinary application operations.

- A new signature may only be added if the business process explicitly allows re-signing.
- Re-signing must preserve the original signature record.
- Any permitted re-signing must be fully audited.

**INV-09: Signed Section Integrity**

A section marked as "Signed" must contain a valid signature record.

It is not possible to have a "Signed" status without an associated signature.

---

## 4. Data and Audit Invariants

**INV-010: Complete Audit Trail**

Every significant action must generate an audit log entry containing:

- Who performed the action.
- When it occurred.
- What action was performed.
- What changed, where applicable.
- The affected record or system object.

Significant actions include:

- Form creation and edits.
- Form submission and authorized amendments.
- Validation overrides.
- Electronic signatures.
- Validation limit changes.
- Training record creation and changes.
- User and site assignment changes.
- Administrative configuration changes.
- Relevant authentication and access events.

Audit records must be protected from unauthorized modification or deletion.

**INV-011: No Silent Data Loss**

The system must protect entered form data from being silently lost during normal application use.

- Saved incomplete forms must remain available to authorized users.
- The system must clearly communicate whether changes have been successfully saved.
- If a network interruption or application error prevents data from being saved, the user must be warned.
- The system must not indicate that data has been saved or submitted when the operation has failed.

**INV-012: PDF Fidelity**

A generated PDF must accurately reflect the specific form record and version at the time of generation, including:

- All recorded data.
- Signatures and initials.
- Timestamps.
- Validation status.
- Documented overrides.
- Applicable site and form identification.

Generating a PDF must not modify the underlying form record.

---

## 5. Security and Access Invariants

**INV-013: Authentication Required**

No protected form data can be viewed, created, edited, or submitted without a successfully authenticated user session.

**INV-14: Role-Based Enforcement**

A user can only perform actions permitted by their assigned role.

Initial roles include:

- Technician.
- Supervisor.
- Administrator.

Permission checks must be enforced by the backend on every applicable request. User interface restrictions alone are insufficient.

**INV-015: Site Access Isolation**

A user can only access records, equipment, and other protected information associated with sites to which they are authorized.

- Site assignments must be enforced throughout the application.
- Access to a record must not be granted merely because a user has an otherwise appropriate role.
- Users assigned to multiple sites may access records from those authorized sites.
- Unauthorized cross-site access must be prevented.

**INV-016: Combined Authorization Requirements**

Permission to perform an action must account for all applicable authorization requirements:

- The user must be authenticated.
- The user's role must permit the action.
- The user must be assigned to the applicable site.
- The user must have current required training when the activity requires it.

Satisfying one authorization requirement does not automatically satisfy the others.

---

## 6. Training and Qualification Invariants

**INV-017: Training Authorization Is Activity-Specific**

Training requirements must be associated with specific activities rather than automatically applied to every form.

Under the current company policy:

- CWP Daily Water Log checks and initials require current annual training.
- Total Chlorine Log checks and initials require current annual training.
- Daily Machine Disinfection Log activities are not subject to this training restriction.

The system must enforce the applicable training requirement before permitting a restricted activity.

**INV-018: Current Training Required for Restricted Activities**

A user cannot perform or initial an activity requiring training when the applicable training qualification is:

- Missing.
- Expired.
- Otherwise invalid.

Training authorization must be verified when the restricted activity is performed, not merely when the user logs into DLD.

**INV-019: Training History Must Be Preserved**

Training renewals and changes must not destroy previous qualification records.

- Training records must retain their associated user, training category or subject, completion date, and expiration date.
- Renewals must preserve the previous training history.
- Expiration prevents future authorization for applicable activities until the qualification is renewed.
- Expiration does not retroactively invalidate log entries properly authorized when they were completed.

**INV-020: Training Requirements Must Support Future Expansion**

The system must support additional training categories and activity restrictions as company policies evolve.

Adding a new training requirement must not unintentionally impose that requirement on unrelated activities.

---

## 7. Site Status and Analytics Invariants

**INV-021: Site Status Must Reflect Actual Records**

A site's operational status must be derived from actual stored log and validation data.

- Status must not be manually represented as a condition unsupported by the underlying records.
- Initial status levels are Normal, Attention Required, Action Required, and Insufficient Data.
- Status indicators must not be presented as clinical safety determinations.

**INV-022: Analytics Must Be Based on Stored Data**

Management analytics must be derived from actual DLD records.

- Counts, overdue records, validation warnings, out-of-range measurements, and overrides must reflect the underlying data.
- Filters must respect the user's authorized site access.
- Analytics must not modify original log records.
- Historical measurement data must remain available for future analysis.

---

## 8. System-Wide Invariants

**INV-023: Single Source of Truth**

There is only one authoritative source record for any given form submission.

- PDFs are generated representations of the underlying record, not independent sources of form data.
- Amendments must remain associated with the original submission.
- Duplicate or conflicting records must not silently replace authoritative records.

**INV-024: Timestamp Accuracy**

All timestamps recorded by the system, including form creation, submission, signatures, and audit entries, must use a consistent and reliable time source.

- Timestamps must accurately represent when the event occurred.
- The system must distinguish between the time an event occurred and the time it was recorded when those times differ.
- Time information must remain consistent across sites.

---

## Notes

- These invariants must be protected in backend business logic and, where appropriate, in the database through constraints, transactions, or other enforcement mechanisms.
- Frontend controls may help users follow the rules but must never be the only mechanism enforcing an invariant.
- Any future feature that would violate an invariant requires an explicit decision to modify or remove that invariant, with stakeholder approval.
- Invariants should remain independent of individual screens or workflows wherever possible.

---

**Document Owner:** Shaun Blair  
**Review Status:** Pending

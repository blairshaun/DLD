# DialysisLogDigitizer (DLD) – Glossary

**Version:** 1.0  
**Last Updated:** October 2026  
**Related Document:** requirements.md (v0.1)

This glossary defines key terms used in the DialysisLogDigitizer project to ensure consistent understanding across clinical staff, developers, and stakeholders.

---

### A

**Acceptable Limit / Acceptable Range**  
The predefined minimum and/or maximum value for a numeric field on a log form (e.g., chlorine residual, conductivity, temperature). Values outside this range trigger a validation warning.

**Audit Trail / Audit Log**  
A chronological record of important actions performed in the system (form creation, edits, submissions, validation overrides, signatures, etc.), including who performed the action and when.

---

### C

**CWP**  
Central Water Purification (system). Refers to the water treatment system that supplies purified water for dialysis.

**CWP Daily Water Log**  
One of the three primary paper forms being digitized. Used to record daily water quality and system parameters.

---

### D

**DLD**  
DialysisLogDigitizer – the name of this project/system.

**Digital Form**  
The electronic version of a paper log sheet that users complete on a tablet.

---

### E

**Electronic Signature (e-Signature)**  
A digital capture of a user’s signature or initials used to authorize or confirm sections of a form. Includes associated metadata (user, timestamp, and form section).

**e-Initials**  
A shortened form of electronic signature consisting of the user’s initials only.

---

### F

**Form Submission**  
The action of finalizing a digital form so that it becomes locked and is considered complete for record-keeping purposes.

---

### O

**Override (Validation Override)**  
The action of deliberately accepting a value that falls outside the acceptable range. Requires a reason to be recorded for audit purposes.

---

### P

**PDF (Printable PDF)**  
A generated document that closely replicates the original paper form layout, containing all entered data, signatures, timestamps, and validation status. Intended for printing or long-term archiving.

**Phase 1**  
The initial release scope of the project, focused on digitizing the three core log forms with validation, e-signatures, and PDF generation.

---

### R

**Real-time Validation**  
Immediate checking of entered data against acceptable limits as the user types or leaves a field, providing instant visual feedback.

**Role-Based Access Control (RBAC)**  
A security approach where users are assigned roles (e.g., Technician, Supervisor, Admin) that determine what actions they are allowed to perform in the system.

---

### S

**Signature Capture**  
The process of collecting an electronic signature or initials via touch input on a tablet.

---

### T

**Tablet-Optimized**
Designed and tested primarily for use on tablet devices, with touch-friendly controls, appropriate font sizes, and responsive layout.

---

### V

**Validation Warning**
A visual and/or textual alert shown when a field value falls outside its acceptable range. Does not necessarily prevent form submission (unless configured as a hard stop).

---

### Common Roles (Phase 1)

| Role          | Description                                              |
|---------------|----------------------------------------------------------|
| **Technician**    | Primary user who completes and submits daily logs       |
| **Supervisor**    | Can review forms, perform overrides, and manage users   |
| **Admin**         | Full system access, including configuration of limits   |

---

**Note:** This glossary will be updated as new terms are introduced during development.
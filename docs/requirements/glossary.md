# DialysisLogDigitizer (DLD) – Glossary

**Version:** 1.2  
**Last Updated:** November 2026  
**Related Document:** requirements.md (v0.3)

This glossary defines key terms used in the DialysisLogDigitizer project to ensure consistent understanding across clinical staff, developers, and stakeholders.

---

### A

**Acceptable Limit / Acceptable Range**  
The predefined minimum and/or maximum value for a numeric field on a log form (e.g., chlorine residual, conductivity, temperature). Values outside this range trigger a validation warning.

**Analytics**  
The collection and presentation of operational information derived from stored DLD records. Initial analytics include log completion counts, overdue or missing logs, validation warnings, out-of-range measurements, and overrides. Advanced analytics and predictive capabilities are outside the initial release scope.

**Authentication**  
The process of verifying the identity of a user before granting access to the application. Typically accomplished through individual login credentials or an approved external identity provider.

**Authorization**  
The process of determining what an authenticated user is permitted to access or perform within the application. Permissions are determined by assigned roles, authorized site assignments, and applicable training qualifications.

**Audit Trail / Audit Log**  
A chronological record of important actions performed in the system (form creation, edits, submissions, validation overrides, signatures, training changes, administrative changes, etc.), including who performed the action and when.

---

### C

**Centralized Hosting**  
An application deployment approach in which DLD operates from a centrally managed hosting environment rather than requiring separate application installations at each clinic or hospital.

**CWP**  
Central Water Purification (system). Refers to the water treatment system that supplies purified water for dialysis.

**CWP Daily Water Log**  
One of the initial paper forms being digitized. Used to record daily water quality and system parameters. Completion and initials require current applicable training authorization.

---

### D

**DLD**  
DialysisLogDigitizer – the name of this project/system.

**Digital Form**  
The electronic version of a paper log sheet that users complete through a supported web browser.

---

### E

**Electronic Signature (e-Signature)**  
A digital capture of a user's signature or initials used to authorize or confirm sections of a form. Includes associated metadata (authenticated user, timestamp, and form section).

**e-Initials**  
A shortened form of electronic signature consisting of the user's initials only.

**Equipment**  
A physical device or system associated with a site and potentially referenced by one or more digital log forms. Examples include dialysis machines, central water purification systems, and portable RO units.

**Expiration Date**  
The date on which a training qualification or authorization is no longer considered current. For training-based authorization, the expiration date determines whether a user may perform the applicable activity.

---

### F

**Form Submission**  
The action of finalizing a digital form so that it becomes locked against ordinary editing and is considered complete for record-keeping purposes. Any permitted correction or amendment must follow authorized procedures and be recorded in the audit trail.

**Form Type**  
A defined category of digital form representing a particular paper log or operational record. Examples include Chlorine Log, Daily Machine Disinfection Log, and CWP Daily Water Log.

---

### L

**Log Record**  
An individual instance of a digital form containing entered information, associated equipment and site references where applicable, signatures, timestamps, and audit history.

---

### M

**Multi-Site Support**  
The ability of DLD to support multiple clinics and hospital locations within one application while maintaining appropriate separation of site-specific records and access permissions.

---

### O

**Override (Validation Override)**  
The action of deliberately accepting a value that falls outside the acceptable range. Requires a reason to be recorded for audit purposes.

---

### P

**PDF (Printable PDF)**  
A generated document that closely replicates the original paper form layout, containing all entered data, signatures, timestamps, and applicable validation information. Intended for printing or long-term archiving.

**Phase 1**  
The initial release scope of the project, focused on digitizing the three core log forms with validation, electronic signatures, and PDF generation. The underlying architecture shall support future multi-site expansion and additional forms.

**Public Wi-Fi Access**  
The ability to access DLD through an internet-connected wireless network outside a clinic's private network. All application communication must use HTTPS, and access to protected records requires authentication and authorization.

---

### Q

**Qualification / Training Qualification**  
A user's documented completion of required training for a specific activity or task. A qualification includes the applicable training category or subject, completion date, expiration date, and associated user.

**Qualified User**  
An authenticated user whose applicable training qualification is current and who has the necessary role and site authorization to perform a particular activity.

---

### R

**Real-Time Validation**  
Immediate checking of entered data against acceptable limits as the user types or leaves a field, providing visual feedback.

**Role-Based Access Control (RBAC)**  
A security approach where users are assigned roles (e.g., Technician, Supervisor, Administrator) that determine what actions they are allowed to perform in the system.

---

### S

**Site**  
A distinct clinic, hospital department, or other operational location using DLD. Each site has a unique identity and may have its own users, equipment, forms, and operational configurations.

**Site Assignment (User-Site Assignment)**  
The association between a user account and one or more sites the user is authorized to access. A user's role and site assignments jointly determine their permissions.

**Site Status Indicator**  
A visual indicator representing the operational status of a site's required logs and recorded exceptions. Initial status levels are Normal, Attention Required, Action Required, and Insufficient Data. The indicator provides an operational overview and is not a clinical safety determination.

**Signature Capture**  
The process of collecting an electronic signature or initials via touch input on a tablet or other supported device.

---

### T

**Tablet-Optimized**  
Designed and tested primarily for use on tablet devices, with touch-friendly controls, appropriate font sizes, and responsive layout.

**Training Record**  
A stored record documenting a user's completion of a training requirement. Includes the training category or subject, completion date, expiration date, and associated user. Training records and changes to them are subject to audit.

**Training-Based Authorization**  
The process of verifying that a user has current required training for a specific activity before allowing that user to perform or initial the applicable log entry. Training requirements are configurable by activity and do not automatically apply to every form.

**Training Expiration**  
The point at which a user's training qualification is no longer current. Expiration prevents future authorization for applicable activities until training is renewed. It does not retroactively invalidate records properly completed while the qualification was current.

---

### V

**Validation Warning**  
A visual and/or textual alert shown when a field value falls outside its acceptable range. Does not necessarily prevent form submission unless configured as a hard stop.

---

### Common Roles (Initial Release)

| Role | Description |
|---|---|
| **Technician** | Primary user who completes and submits daily logs, subject to applicable role, site, and training authorization requirements. |
| **Supervisor** | Can review forms, perform authorized overrides, review records, and manage assigned site activities. |
| **Administrator** | Manages authorized application configuration, users, site assignments, and system settings according to assigned administrative permissions. |

---

### Initial Training Policy Example

Under the current company policy:

| Log / Activity | Training Requirement |
|---|---|
| CWP Daily Water Log checks and initials | Annual training required |
| Total Chlorine Log checks and initials | Annual training required |
| Daily Machine Disinfection Log | No training restriction currently defined by this policy |

Training requirements are tied to specific activities. Additional training categories and associated activities may be introduced as company policies evolve, such as acid mixing training and related logs.

The application must retain historical training records so that previously completed and properly authorized log entries remain supported by the qualification status in effect at the time.

---

**Note:** This glossary will be updated as new terms and concepts are introduced during development.
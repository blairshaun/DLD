# DialysisLogDigitizer (DLD) – Requirements

**Version:** 0.1  
**Last Updated:** November 2026  
**Status:** Draft  
**Related Documents:** 
- invariants.md (v0.1)
- glossary.md (v0.1)
- user_stories.md (v0.1)   

---

## 1. Overview

DialysisLogDigitizer (DLD) is a secure, multi-site web application designed to convert paper-based dialysis, equipment maintenance, and water treatment logs into validated digital records.

DLD will provide a centralized application accessible through modern web browsers on tablets, desktop computers, and other authorized devices.

The system will support multiple clinics and hospital locations, with site-specific access to forms, equipment records, users, and operational data.

### 1.1 Core Purpose

Initial forms to be digitized:

- Chlorine Log
- Daily Machine Disinfection Log
- CWP (Central Water Purification) Daily Water Log

Future forms may include, but are not limited to:

- Portable Reverse Osmosis (RO) Log
- Additional water treatment logs
- Additional equipment operation and maintenance logs
- Site-specific clinical and operational logs

Staff will complete digital forms with:

- Real-time validation against configurable acceptable limits
- Electronic signatures and initials
- Training-based authorization for applicable logging activities
- Documented overrides and audit trails
- Generation of printable and archivable PDF records

### 1.2 Long-Term Vision

DLD will provide a scalable digital logging platform capable of supporting multiple dialysis clinics, acute dialysis departments, and hospital environments.

New sites, equipment categories, and log forms should be added through configuration and incremental development without requiring fundamental changes to the application architecture.

---

## 2. Goals

- Eliminate paper-based logging for supported forms.
- Reduce transcription errors through real-time validation.
- Provide auditable electronic records with electronic signatures.
- Ensure only appropriately trained and authorized personnel can initial applicable log entries.
- Generate consistent, printable PDF outputs.
- Support multiple clinics and hospital locations within one application.
- Provide secure access from authorized devices using public or private Wi-Fi.
- Restrict access to site-specific information according to user permissions.
- Provide management with a quick visual overview of site logging activity.
- Provide basic analytics to identify trends, recurring problems, and operational concerns.
- Support future expansion of equipment categories and digital log forms.
- Minimize deployment and maintenance requirements for participating clinics.
- Deliver a practical, maintainable system using Python.

---

## 3. Scope

### 3.1 In Scope (Phase 1)

- Digital versions of the three initial log forms.
- Multi-site application architecture.
- Site-specific user access and data separation.
- User authentication and role-based authorization.
- Assignment of users to one or more authorized sites.
- Training-based authorization for applicable log entries and electronic initials.
- Recording of training completion and expiration dates.
- Real-time field validation against configurable acceptable ranges.
- Documented overrides with audit trails.
- Electronic signatures and initials.
- PDF generation of completed logs.
- Secure storage of completed forms and associated metadata.
- Tablet-optimized responsive web interface.
- Secure browser access over public and private Wi-Fi.
- Centralized application deployment, subject to hosting and IT requirements.
- Basic site status indicators.
- Basic management analytics using stored application data.

### 3.2 Future Expansion

- Additional clinics and hospital locations.
- Acute dialysis department support.
- Additional equipment categories and digital log forms.
- Portable RO equipment logs.
- Expanded administrative and supervisory capabilities.
- Additional training categories and competency tracking.
- Advanced analytics and reporting.
- More configurable management dashboards.
- Additional operational reporting and management tools.

### 3.3 Out of Scope (Phase 1)

- Integration with existing EMR or hospital information systems.
- Offline-first / Progressive Web App (PWA) functionality.
- Advanced predictive analytics and automated recommendations.
- Complex customizable report builders.
- Hardware signature pads.
- Automated equipment communication or data collection.

---

## 4. Functional Requirements

### 4.1 Form Management

- FR-01: System shall provide digital versions of supported paper forms.
- FR-02: Each digital form shall closely mirror the layout and fields of its corresponding paper form.
- FR-03: Users shall be able to create, edit (while incomplete), and submit forms.
- FR-04: Submitted forms shall be locked from further editing except through an authorized correction or amendment process.
- FR-05: System shall support the addition of new form types without requiring fundamental changes to the application architecture.
- FR-06: Forms shall be associated with the applicable site and, where relevant, equipment.
- FR-07: System shall maintain form-specific validation rules and configuration.

### 4.2 Validation

- FR-08: System shall perform real-time validation of numeric fields against configurable acceptable ranges.
- FR-09: Out-of-range values shall be clearly highlighted with visual indicators and warning messages.
- FR-010: Users shall be able to override validation warnings with a documented reason when authorized.
- FR-011: All overrides shall be recorded in the audit trail.
- FR-012: Required fields must be completed before submission is allowed.
- FR-013: Validation rules shall be configurable without requiring changes to unrelated application functionality.

### 4.3 Electronic Signatures and Initials

- FR-014: System shall capture electronic signatures or initials for relevant form sections and individual log entries.
- FR-015: Signature capture shall support touch input on tablets.
- FR-016: Each signature or initial shall record the authenticated user, timestamp, and related form section or entry.
- FR-017: Signed sections and entries shall be visually indicated as complete.
- FR-018: Signed and submitted records shall be protected against unauthorized alteration.
- FR-019: System shall verify that a user has the required role, site authorization, and current training qualification before permitting applicable signatures or initials.
- FR-020: System shall prevent users from initialing log entries for which their required training is missing, expired, or otherwise invalid.
- FR-021: Training authorization shall be applicable to the specific logging activity, form, or task as configured.
- FR-022: System shall preserve the training qualification and authorization status associated with a completed signature or initial for historical verification.

### 4.4 Training and Qualification Management

- FR-023: System shall maintain training records associated with individual user accounts.
- FR-024: Training records shall include, at minimum, the training category or subject, completion date, expiration date, and applicable user.
- FR-025: System shall support annual training renewal requirements for designated logging activities.
- FR-026: Authorized supervisors or administrators shall be able to record and update training completion information.
- FR-027: System shall determine whether a user's training is current at the time of an applicable signature or initial.
- FR-028: Expired or missing training shall prevent the user from initialing affected log entries.
- FR-029: Training expiration shall not invalidate previously authorized signatures or submitted records.
- FR-030: Training completion, renewal, expiration, and administrative changes shall be recorded in the audit trail.
- FR-031: Authorized supervisors and administrators shall be able to review training status for users within their authorized sites.

### 4.5 PDF Generation

- FR-032: System shall generate a printable PDF of any completed form.
- FR-033: PDF shall closely resemble the original paper form layout.
- FR-034: PDF shall include all entered data, signatures, timestamps, and applicable validation information.
- FR-035: Authorized users shall be able to download or print PDFs directly from their devices.
- FR-036: Generated PDFs shall retain their association with the original site, form, equipment, and record.

### 4.6 Multi-Site Management

- FR-037: System shall support multiple independent clinics and hospital locations.
- FR-038: Each site shall have a unique identifier.
- FR-039: Each submitted form shall be associated with the site where the record originated.
- FR-040: Users shall be assigned access to one or more authorized sites.
- FR-041: Users shall only access site records for which they have explicit authorization.
- FR-042: Authorized administrative users shall be able to manage site information and user-site assignments.
- FR-043: System shall support site-specific forms, equipment, training requirements, and operational configurations.
- FR-044: System shall allow new sites to be added without requiring a separate application installation for each site, where centralized hosting is used.

### 4.7 Authentication and Authorization

- FR-045: System shall require individual user authentication before granting access to protected application functionality.
- FR-046: Authentication shall support secure username/password access or an appropriately secured external authentication provider.
- FR-047: System shall implement role-based access control.
- FR-048: Minimum roles shall include:
  - Technician
  - Supervisor
  - Administrator
- FR-049: Permissions shall determine which actions users can perform, including creating, editing, signing, submitting, reviewing, correcting, and administering records.
- FR-050: Site authorization shall be enforced independently of user role.
- FR-051: Users with access to multiple sites shall be able to select or switch between authorized sites.
- FR-052: System shall prevent unauthorized access to records by manipulating URLs, identifiers, or request parameters.
- FR-053: Administrative access shall be restricted to appropriately authorized users.
- FR-054: User access, training authorization, and permission changes shall be recorded in the audit trail.

### 4.8 Data and Audit Management

- FR-055: System shall securely store all submitted forms and associated metadata.
- FR-056: System shall maintain an audit log of key actions, including creation, editing, submission, overrides, signatures, corrections, training changes, and administrative changes.
- FR-057: Audit records shall identify the user, action, timestamp, and affected record.
- FR-058: Submitted records and their audit history shall be retained according to configurable retention requirements.
- FR-059: System shall preserve the originating site and user identity throughout the record's lifecycle.
- FR-060: Authorized users shall be able to retrieve historical records according to their permissions.
- FR-061: System shall retain structured measurement data suitable for historical review and analytics.

### 4.9 Site Status Monitoring

- FR-062: System shall provide a visual status indicator for each site.
- FR-063: Site status shall be calculated using applicable log completion timeliness and unresolved validation exceptions.
- FR-064: Site status shall distinguish the following conditions:
  - Normal: Required logs are current and no configured unresolved exceptions require attention.
  - Attention Required: Overdue, missing, or pending-review items exist.
  - Action Required: Serious unresolved exceptions require attention.
  - Insufficient Data: Available information is insufficient to determine site status.
- FR-065: Site status shall be represented using a simple visual indicator, such as a color, symbol, and descriptive label.
- FR-066: Authorized users shall be able to select a site indicator to review the records and conditions contributing to its status.
- FR-067: Site status shall be based on recorded application data rather than manually selected status values.
- FR-068: Site status shall not be represented as a determination of overall clinical safety or equipment fitness.

### 4.10 Management Analytics

- FR-069: System shall provide a basic analytics page for authorized management users.
- FR-070: Initial analytics shall include:
  - Log completion counts.
  - Overdue or missing logs.
  - Validation warnings and out-of-range measurements.
  - Documented validation overrides.
- FR-071: Analytics shall support filtering by site, date range, and form type.
- FR-072: System shall retain structured historical measurements to support basic trend analysis.
- FR-073: Authorized management users shall be able to review historical data to identify recurring issues and operational trends.
- FR-074: Analytics shall use existing DLD records and shall not require duplicate manual data entry.
- FR-075: Analytics capabilities shall be expandable as management reporting needs evolve.

---

## 5. Non-Functional Requirements

### 5.1 Usability

- NFR-01: Interface must be fully usable on tablets, the primary target devices.
- NFR-02: Forms should be completable with minimal training.
- NFR-03: Controls and input targets shall be touch-friendly.
- NFR-04: Application shall provide a consistent user experience across supported sites.
- NFR-05: Application shall function through modern web browsers without requiring specialized client software.
- NFR-06: Site status indicators and management summaries shall be easy to understand without requiring technical knowledge.

### 5.2 Performance

- NFR-07: Form validation feedback must appear within 500ms under normal operating conditions.
- NFR-08: PDF generation should complete in under 5 seconds for a typical form.
- NFR-09: Application shall support concurrent users across multiple sites.
- NFR-010: Performance shall remain acceptable as the number of sites, users, forms, and historical records increases.

### 5.3 Reliability and Data Integrity

- NFR-011: Data must not be lost due to accidental browser refresh or temporary network interruption during normal operation.
- NFR-012: Incomplete form entries shall be saved through an appropriate draft-saving mechanism.
- NFR-013: Submitted records shall be protected against unauthorized modification or deletion.
- NFR-014: System shall support routine database backups and recovery.
- NFR-015: Audit history shall be protected against unauthorized modification.
- NFR-016: Site-specific records shall remain correctly associated with their originating site.
- NFR-017: Historical training and authorization information shall remain available for verification of previously completed records.
- NFR-018: Site status and analytics shall be derived from stored records and clearly reflect the reporting period and available data.

### 5.4 Security

- NFR-019: All application access shall use HTTPS, including access over public Wi-Fi.
- NFR-020: Authentication credentials shall be securely stored and protected.
- NFR-021: User sessions shall use secure session-management practices, including appropriate expiration and protection against session theft.
- NFR-022: Sensitive information, including signatures and any patient-related information, shall be protected at rest.
- NFR-023: Authorization shall be enforced on the server for every protected operation.
- NFR-024: Site-specific data shall be isolated so users cannot access another site's information without explicit authorization.
- NFR-025: Public internet accessibility shall not permit anonymous access to protected records or administrative functionality.
- NFR-026: System shall follow applicable organizational security requirements and relevant healthcare data protection requirements.

### 5.5 Maintainability and Scalability

- NFR-027: Solution shall be primarily written in Python.
- NFR-028: Codebase shall follow modern Python best practices and be documented.
- NFR-029: Validation limits, training requirements, and site-specific configurations shall be externalized rather than hard-coded.
- NFR-030: New sites, equipment categories, and forms should be introduced with minimal impact on existing functionality.
- NFR-031: Application architecture shall support centralized hosting and future growth.
- NFR-032: Deployment shall minimize dependencies on individual clinic workstations and local network infrastructure.
- NFR-033: Analytics and status monitoring shall be designed to allow additional reporting features without requiring fundamental changes to the application.

---

## 6. Technical Preferences

- **Backend:** Python with FastAPI preferred; Django acceptable.
- **Frontend:** Responsive web technology suitable for tablets and desktop browsers.
- **Database:** PostgreSQL preferred for multi-site production deployment; SQLite acceptable for local development and prototyping.
- **PDF Generation:** Python library such as ReportLab or WeasyPrint.
- **Authentication:** Secure session-based authentication preferred; external identity provider integration may be considered when required by organizational IT.
- **Authorization:** Role-based access control combined with site-level permissions and training-based task authorization.
- **Hosting:** Centrally hosted web application preferred, subject to organizational IT and security approval.
- **Deployment:** Standardized, repeatable deployment with minimal clinic-side installation requirements.
- **Communication:** HTTPS for all application traffic.
- **Source Control:** Git and GitHub.

Technical decisions shall prioritize security, maintainability, portability, and ease of deployment.

---

## 7. Acceptance Criteria (Phase 1)

- All three initial forms can be completed on a tablet.
- Real-time validation works correctly against defined limits.
- Electronic signatures and initials can be captured and stored.
- Users without current required training cannot initial applicable log entries.
- Training completion and expiration can be recorded and reviewed.
- High-quality printable PDFs can be generated.
- Users can authenticate securely.
- User roles and site permissions are enforced.
- Records are associated with the correct site.
- Unauthorized users cannot access protected records or other sites' data.
- Application is accessible through an approved public or private Wi-Fi connection using HTTPS.
- Each site has an automatically calculated status indicator.
- Authorized management users can view basic operational analytics.
- Historical measurements can be retrieved for basic trend analysis.
- System can support the addition of another site without fundamental architectural changes.
- Core functionality is stable, auditable, and securely stored.

---

## 8. Assumptions

- Users will access DLD through modern web browsers on tablets, desktop computers, or other authorized devices.
- Participating sites may include outpatient dialysis clinics and acute hospital dialysis departments.
- Users may access DLD through public Wi-Fi or private organizational networks.
- Public internet access and hosting arrangements will be subject to appropriate organizational IT and security approval.
- Each site will identify its required forms, equipment, users, and validation limits.
- Acceptable limits for each field will be provided by the appropriate clinical or technical stakeholders.
- Training requirements and renewal intervals will be provided by the appropriate clinical or organizational authorities.
- Users must have current required training to initial applicable logging activities.
- Authorized supervisors or administrators will maintain training records in DLD.
- Original paper forms will be supplied as references for layout and fields.
- Centralized hosting is preferred to minimize installation and maintenance requirements at individual sites.
- Database and hosting infrastructure will be selected according to actual deployment and security requirements.
- No integration with external hospital systems is required in Phase 1.

---

## 9. Architectural Principles

1. **Multi-site from the beginning:** The data model and authorization system shall account for multiple sites, even if initial deployment is limited to one.
2. **Site-specific access:** User roles and site assignments shall jointly determine access to application functionality and records.
3. **Training-based authorization:** Permission to initial applicable log entries shall depend on current training qualifications in addition to normal user and site permissions.
4. **Configurable forms:** New forms and equipment logs should be introduced without redesigning the application.
5. **Centralized management:** Prefer one centrally managed application over separate installations at each clinic when organizational requirements permit.
6. **Security by design:** Public network accessibility shall never imply public access to protected information.
7. **Record integrity:** Submitted records, signatures, training history, and audit history must be protected against unauthorized alteration.
8. **Management visibility:** Site status and basic analytics shall provide useful operational information derived from actual application records.
9. **Incremental development:** The initial implementation shall remain focused on the three Phase 1 forms while preserving the ability to expand.

---

**Document Owner:** Shaun Blair  
**Reviewers:** Clinical stakeholders + Development team

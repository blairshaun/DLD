"""Phase 1 values stored in the database."""

ROLE_TECHNICIAN = "technician"
ROLE_SUPERVISOR = "supervisor"
ROLE_ADMINISTRATOR = "administrator"
ROLES = (ROLE_TECHNICIAN, ROLE_SUPERVISOR, ROLE_ADMINISTRATOR)

STATUS_DRAFT = "draft"
STATUS_SUBMITTED = "submitted"
STATUS_ARCHIVED = "archived"
FORM_STATUSES = (STATUS_DRAFT, STATUS_SUBMITTED, STATUS_ARCHIVED)

CADENCE_DAILY = "daily"
REPEAT_SITE = "site"
REPEAT_EQUIPMENT = "equipment"

KIND_SIGNATURE = "signature"
KIND_INITIALS = "initials"

ACTIVITY_TOTAL_CHLORINE = "total_chlorine_log"
ACTIVITY_CWP_WATER = "cwp_daily_water_log"
TRAINING_GATED_ACTION = "checks_and_initials"
TRAINING_VALIDITY_DAYS = 365

AUTH_LOGIN = "auth.login"
AUTH_LOGIN_FAILED = "auth.login_failed"
AUTH_LOGOUT = "auth.logout"
AUTH_LOCKOUT = "auth.lockout"

INVALID_LOGIN_MESSAGE = "Invalid username or password."
LOCKED_MESSAGE = "This account is locked. Try again later."

"""FMS error codes.

Ranges (design guide 15.3):
  FMS-S1xx  Shift gates and shift entry
  FMS-W1xx  Meters and drift
  FMS-T2xx  Tanks, dips and deliveries
  FMS-P3xx  Posting and accounting setup
  FMS-I4xx  Integrations
  FMS-C5xx  Corrections and cancellation
  FMS-M6xx  Masters and settings (D36, proposed)

Usage:
    from forecourt.errors import FMSValidationError
    raise FMSValidationError("FMS-S101", _("Closing reading below opening on nozzle {0}. Correct the reading or tick Rollover.").format(nozzle))
"""

import frappe
from frappe import _


class FMSValidationError(frappe.ValidationError):
	"""Validation error with a mandatory FMS error code."""

	def __init__(self, code: str, message: str) -> None:
		self.code = code
		super().__init__(f"[{code}] {message}")


class FMSPermissionError(frappe.PermissionError):
	"""Permission error with a mandatory FMS error code."""

	def __init__(self, code: str, message: str) -> None:
		self.code = code
		super().__init__(f"[{code}] {message}")


# ---------------------------------------------------------------------------
# FMS-S1xx  Shift gates
# ---------------------------------------------------------------------------

FMS_S101 = "FMS-S101"  # Closing reading below opening; rollover not ticked
FMS_S102 = "FMS-S102"  # Opening reading does not match previous closing
FMS_S103 = "FMS-S103"  # Tank has no closing dip
FMS_S104 = "FMS-S104"  # Nozzle reading row has no cashier
FMS_S105 = "FMS-S105"  # Cashier has unclassified difference
FMS_S106 = "FMS-S106"  # Tank variance outside tolerance without reason/approval
FMS_S107 = "FMS-S107"  # Customer over credit limit without approval
FMS_S108 = "FMS-S108"  # Credit litres exceed metered litres for product
FMS_S109 = "FMS-S109"  # Expense line missing type or above limit
FMS_S110 = "FMS-S110"  # Shift window overlaps another submitted shift
FMS_S111 = "FMS-S111"  # Payment feed entries not assigned to a cashier
FMS_S112 = "FMS-S112"  # Price segment has no meter readings
FMS_S113 = "FMS-S113"  # Draft Fuel Own Use entry in shift window
FMS_S114 = "FMS-S114"  # Duplicate mobile money / card reference
FMS_S115 = "FMS-S115"  # Test volume above nozzle per-shift limit (D29, proposed)
FMS_S116 = "FMS-S116"  # Another draft shift is open at this station
FMS_S117 = "FMS-S117"  # Reserved
FMS_S118 = "FMS-S118"  # No price for a fuel item at this station on the shift date
FMS_S119 = "FMS-S119"  # No active shift template for the station
FMS_S120 = "FMS-S120"  # Close Shift already in progress for this shift (reserved FMS-U07)
FMS_S121 = "FMS-S121"  # Opening meter reading or tank opening litres changed on a shift
FMS_S122 = "FMS-S122"  # Draft shift cannot be abandoned, or an abandoned shift was edited/submitted
FMS_S123 = "FMS-S123"  # Meter or tank row added, deleted, duplicated or replaced after the shift was created
FMS_S124 = "FMS-S124"  # Meter or tank row incomplete, or its fixed fields (nozzle, segment, price, basis) were changed
FMS_S125 = "FMS-S125"  # Service invoice does not meet the shift service-invoice rules
FMS_S126 = (
	"FMS-S126"  # Shift item sale is a fuel or stock item (dry stock and shop sales are outside the MVP)
)

# ---------------------------------------------------------------------------
# FMS-W1xx  Meters and drift
# ---------------------------------------------------------------------------

FMS_W102 = "FMS-W102"  # Meter value exceeds nozzle maximum
FMS_W103 = "FMS-W103"  # Meter drift beyond tolerance without reason
FMS_W104 = "FMS-W104"  # Previous shift is still a draft; opening values may be provisional

# ---------------------------------------------------------------------------
# FMS-T2xx  Tanks, dips and deliveries
# ---------------------------------------------------------------------------

FMS_T201 = "FMS-T201"  # No calibration chart valid on date (chart mode only)
FMS_T202 = "FMS-T202"  # Dip exceeds chart maximum depth
FMS_T203 = "FMS-T203"  # Tank rose without a submitted GRN explaining the rise
FMS_T204 = "FMS-T204"  # Draft GRN in the shift window
FMS_T205 = "FMS-T205"  # Delivery shortage beyond tolerance without reason
FMS_T206 = "FMS-T206"  # GRN missing delivery dip for a required tank

# ---------------------------------------------------------------------------
# FMS-P3xx  Posting and accounting setup
# ---------------------------------------------------------------------------

FMS_P301 = "FMS-P301"  # Mode of Payment has no account for company
FMS_P302 = "FMS-P302"  # Negative stock in tank warehouse
FMS_P303 = "FMS-P303"  # Station has no till account (or no safe account when drops are posted)
FMS_P304 = "FMS-P304"  # Forecourt Company Settings account missing for a posting this shift needs
FMS_P305 = "FMS-P305"  # Shift already has posted documents; posting is not repeated
FMS_P306 = "FMS-P306"  # Expense Type has no expense account for the company
FMS_P399 = "FMS-P399"  # Unexpected error; see Error Log for details

# ---------------------------------------------------------------------------
# FMS-I4xx  Integrations
# ---------------------------------------------------------------------------

FMS_I401 = "FMS-I401"  # Payment feed message failed to parse or map

# ---------------------------------------------------------------------------
# FMS-C5xx  Corrections and cancellation
# ---------------------------------------------------------------------------

FMS_C501 = "FMS-C501"  # Shift Correction needs director approval
FMS_C502 = "FMS-C502"  # Shift-generated document cannot be cancelled directly
FMS_C503 = "FMS-C503"  # Only latest closed shift at station can be cancelled
FMS_C504 = "FMS-C504"  # Correction raises a sale; walk-in sale increase not supported
FMS_C505 = "FMS-C505"  # Shift has no walk-in Sales Invoice to credit

# ---------------------------------------------------------------------------
# FMS-M6xx  Masters and settings (D36, proposed)
# ---------------------------------------------------------------------------

FMS_M601 = "FMS-M601"  # Station code does not match pattern
FMS_M602 = "FMS-M602"  # Account belongs to wrong company or wrong type
FMS_M603 = "FMS-M603"  # Sales basis not consistent with recorded meters
FMS_M604 = "FMS-M604"  # Tank capacity or safe fill invalid
FMS_M605 = "FMS-M605"  # Calibration chart depths/volumes not strictly increasing
FMS_M606 = "FMS-M606"  # Nozzle tank belongs to another station
FMS_M607 = "FMS-M607"  # Last nozzle readings can only be changed by a shift or Meter Change
FMS_M608 = "FMS-M608"  # Fuel Tank cannot be deleted: it has stock history
FMS_M609 = "FMS-M609"  # Nozzle opening readings cannot be changed after a shift references this nozzle
FMS_M610 = "FMS-M610"  # Fuel Tank opening dip cannot be changed after stock has been recorded
FMS_M630 = "FMS-M630"  # Station Group has children — cannot unset Is Group


# ---------------------------------------------------------------------------
# P399 wrapper — unexpected errors in whitelisted methods and background jobs
# ---------------------------------------------------------------------------

from contextlib import contextmanager


@contextmanager
def fms_error_wrapper(operation: str):
	"""Catch unexpected exceptions, log to Error Log, re-raise as FMS-P399.

	Use this in whitelisted methods and background job entry points so that
	station roles never see a raw Python traceback.

	Example::

	    with fms_error_wrapper("close_shift"):
	        _do_close(shift_name)
	"""
	try:
		yield
	except (FMSValidationError, FMSPermissionError, frappe.ValidationError, frappe.PermissionError):
		raise
	except Exception:
		ref = frappe.log_error(frappe.get_traceback(), f"FMS-P399 {operation}")
		raise FMSValidationError(
			FMS_P399,
			_(
				"An unexpected error occurred in {0}. "
				"Reference: {1}. "
				"Please contact your system administrator."
			).format(operation, ref.name if ref else "—"),
		) from None

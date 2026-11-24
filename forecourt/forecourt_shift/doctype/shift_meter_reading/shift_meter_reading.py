from frappe.model.document import Document

from forecourt.forecourt_shift import row_guard


class ShiftMeterReading(Document):
	def validate(self) -> None:
		row_guard.guard_direct_save(self, is_meter=True)

	def on_trash(self) -> None:
		row_guard.guard_direct_delete(self, is_meter=True)

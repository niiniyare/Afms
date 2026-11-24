"""Forecourt Incident: a plain record of something that happened at a station. It posts nothing."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document


class ForecourtIncident(Document):
	def validate(self) -> None:
		self._check_shift()
		if self.status == "Resolved" and not self.resolution:
			frappe.throw(_("Describe how the incident was resolved before marking it resolved."))

	def _check_shift(self) -> None:
		if not self.shift:
			return
		station = frappe.db.get_value("Forecourt Shift", self.shift, "station")
		if station != self.station:
			frappe.throw(
				_("Shift {0} belongs to station {1}, not {2}.").format(self.shift, station, self.station)
			)

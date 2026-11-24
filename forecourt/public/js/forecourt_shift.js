// Forecourt Shift client script
// F03: live calculations (debounce → preview())
// F11: Resolve buttons on cashier and tank rows

frappe.ui.form.on("Forecourt Shift", {
	setup(frm) {
		frm._preview_timer = null;
	},

	refresh(frm) {
		_schedule_preview(frm);
	},
});

// ---- Resolve button on Shift Cashier rows ----
frappe.ui.form.on("Shift Cashier", {
	form_render(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.cashier || flt(row.difference) === 0) return;
		if (row.resolved) return;
		const grid_form = frm.cur_grid_row?.grid_form;
		if (!grid_form) return;
		const $target = grid_form.fields_dict?.resolved?.$wrapper;
		if (!$target || $target.find(".btn-fms-resolve").length) return;
		const $btn = $('<button class="btn btn-xs btn-primary btn-fms-resolve ml-2">')
			.text(__("Resolve"))
			.appendTo($target);
		$btn.on("click", () => {
			frappe.call({
				method: "forecourt.forecourt_shift.doctype.forecourt_shift.forecourt_shift.add_resolution",
				args: { shift_name: frm.docname, resolution_for: "Cashier", ref: row.cashier },
				callback() {
					frm.reload_doc();
				},
			});
		});
	},
});

// ---- Resolve button on Shift Tank Dip rows ----
frappe.ui.form.on("Shift Tank Dip", {
	form_render(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.tank || row.within_tolerance) return;
		const grid_form = frm.cur_grid_row?.grid_form;
		if (!grid_form) return;
		const $target = grid_form.fields_dict?.needs_approval?.$wrapper;
		if (!$target || $target.find(".btn-fms-resolve").length) return;
		const $btn = $('<button class="btn btn-xs btn-primary btn-fms-resolve ml-2">')
			.text(__("Resolve Variance"))
			.appendTo($target);
		$btn.on("click", () => {
			frappe.call({
				method: "forecourt.forecourt_shift.doctype.forecourt_shift.forecourt_shift.add_resolution",
				args: { shift_name: frm.docname, resolution_for: "Tank", ref: row.tank },
				callback() {
					frm.reload_doc();
				},
			});
		});
	},
});

// ---- Meter Reading grid: enter moves to next row ----
frappe.ui.form.on("Shift Meter Reading", {
	closing_elec_cash(frm) {
		_schedule_preview(frm);
	},
	closing_elec_meter(frm) {
		_schedule_preview(frm);
	},
	closing_man_meter(frm) {
		_schedule_preview(frm);
	},
	rollover_elec_cash(frm) {
		_schedule_preview(frm);
	},
	rollover_elec_meter(frm) {
		_schedule_preview(frm);
	},
	rollover_man_meter(frm) {
		_schedule_preview(frm);
	},
	test_volume_l(frm) {
		_schedule_preview(frm);
	},
});

// ---- Tank Dip grid ----
frappe.ui.form.on("Shift Tank Dip", {
	dip_mm(frm) {
		_schedule_preview(frm);
	},
	dip_l(frm) {
		_schedule_preview(frm);
	},
	water_mm(frm) {
		_schedule_preview(frm);
	},
	water_l(frm) {
		_schedule_preview(frm);
	},
});

// ---- Cashier / Collection grids ----
frappe.ui.form.on("Shift Cash Count", {
	amount(frm) {
		_schedule_preview(frm);
	},
});

frappe.ui.form.on("Shift Collection", {
	amount(frm) {
		_schedule_preview(frm);
	},
	collection_type(frm) {
		_schedule_preview(frm);
	},
});

frappe.ui.form.on("Shift Credit Sale", {
	qty(frm) {
		_schedule_preview(frm);
	},
	amount(frm) {
		_schedule_preview(frm);
	},
});

frappe.ui.form.on("Shift Item Sale", {
	qty(frm) {
		_schedule_preview(frm);
	},
	rate(frm) {
		_schedule_preview(frm);
	},
});

function _preview_allowed(frm) {
	return (
		!frm.is_new() &&
		frm.doc.docstatus === 0 &&
		!["Abandoned", "Closing", "Closed"].includes(frm.doc.status)
	);
}

function _schedule_preview(frm) {
	if (!_preview_allowed(frm)) return;
	clearTimeout(frm._preview_timer);
	frm._preview_timer = setTimeout(() => _run_preview(frm), 600);
}

const _PREVIEW_TOTALS = [
	"total_fuel_volume",
	"total_fuel_amount",
	"total_item_amount",
	"total_credit",
	"total_mobile",
	"total_card",
	"total_cash",
	"total_expenses",
	"total_difference",
	"total_tank_variance_l",
];

function _run_preview(frm) {
	if (!_preview_allowed(frm)) return;
	frappe.call({
		method: "forecourt.forecourt_shift.doctype.forecourt_shift.forecourt_shift.preview",
		args: { shift_name: frm.doc.name, doc: JSON.stringify(frm.doc) },
		freeze: false,
		callback(r) {
			if (!r.message) return;
			_apply_preview(frm, r.message);
		},
		error() {},
	});
}

function _apply_preview(frm, d) {
	if (d.errors) {
		frm._fms_preview_errors = d.errors;
		_show_preview_errors(frm, d.errors);
		return;
	}
	frm._fms_preview_errors = null;
	_PREVIEW_TOTALS.forEach((f) => {
		if (d[f] !== undefined && frm.doc[f] !== d[f]) {
			frm.doc[f] = d[f];
			frm.refresh_field(f);
		}
	});
	Object.entries(d.rows || {}).forEach(([table, rows]) => {
		let changed = false;
		(frm.doc[table] || []).forEach((row) => {
			const values = rows[row.name];
			if (!values) return;
			Object.entries(values).forEach(([f, v]) => {
				if (row[f] !== v) {
					row[f] = v;
					changed = true;
				}
			});
		});
		if (changed) frm.refresh_field(table);
	});
	if (d.readiness) {
		frm._fms_readiness_data = d.readiness;
		frm.trigger("fms_render_readiness");
	}
}

function _show_preview_errors(frm, errors) {
	const $html = frm.fields_dict.readiness_html && frm.fields_dict.readiness_html.$wrapper;
	if (!$html) return;
	const items = errors.map((e) => `<li>${frappe.utils.escape_html(String(e))}</li>`).join("");
	$html.html(
		`<div class="alert alert-warning" style="margin:6px 0"><strong>${__(
			"Cannot calculate yet"
		)}</strong><ul style="margin:6px 0 0 16px">${items}</ul></div>`
	);
}

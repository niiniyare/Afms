const SHIFT_METHOD = "forecourt.forecourt_shift.doctype.forecourt_shift.forecourt_shift";
const ENTRY_STATUSES = ["Open", "Counting"];
const DRAFT_STATUSES = [...ENTRY_STATUSES, "Reconciled", "Pending Approval"];

const is_draft = (frm) =>
	!frm.is_new() && frm.doc.docstatus === 0 && DRAFT_STATUSES.includes(frm.doc.status);
const is_entry = (frm) => is_draft(frm) && ENTRY_STATUSES.includes(frm.doc.status);

frappe.ui.form.on("Forecourt Shift", {
	setup(frm) {
		frm.set_query("shift_template", () => ({
			filters: { station: frm.doc.station || "", active: 1 },
		}));
		frm.set_query("reason", "resolutions", (doc, cdt, cdn) => {
			const target = locals[cdt][cdn].resolution_for;
			const filters = { disabled: 0 };
			if (target === "Cashier") filters.applies_to_cashier = 1;
			if (target === "Tank") filters.applies_to_tank = 1;
			return { filters };
		});

		// A large shift closes in a background job (F16).
		frappe.realtime.on("shift_closed", (data) => {
			if (data.shift !== frm.docname) return;
			frm.reload_doc();
			if (data.error) {
				frappe.msgprint({
					title: __("Close Failed"),
					message: __("Background close failed. See document comments for details."),
					indicator: "red",
				});
			}
		});
	},

	refresh(frm) {
		if (!frm.is_new()) {
			// The approval workflow would otherwise show approval_state as the form status.
			frm.page.set_indicator(...forecourt.shift.indicator(frm.doc.status));
		}

		// Rows are created with the shift; the server refuses added or deleted ones (FMS-S123).
		for (const table of ["meter_readings", "tank_dips", "prices"]) {
			frm.set_df_property(table, "cannot_add_rows", !frm.is_new());
			frm.set_df_property(table, "cannot_delete_rows", !frm.is_new());
		}
		const meters = frm.doc.meter_readings || [];
		for (const meter of ["elec_meter", "man_meter"]) {
			frm.get_field("meter_readings").grid.update_docfield_property(
				`closing_${meter}`,
				"in_list_view",
				meters.some((row) => row[`rec_${meter}`]) ? 1 : 0
			);
		}
		frm.get_field("meter_readings").grid.reset_grid();

		frm.get_field("readiness_html").$wrapper.empty();
		frm.toggle_display("section_readiness", is_draft(frm));
		if (is_draft(frm)) {
			add_actions(frm);
			if (frm.perm[0]?.write) run_preview(frm);
			else load_readiness(frm);
		}

		if (frm.doc.status === "Abandoned") {
			frm.disable_form();
			frm.set_intro(__("This shift was abandoned. It is read-only."), "red");
		} else if (frm.doc.status === "Closing") {
			frm.disable_save();
			frm.set_intro(__("Closing in background…"), "blue");
		}
	},

	add_expense(frm) {
		forecourt.shift.open_new_row(frm, "collections", { collection_type: "Expense" });
	},

	new_own_use(frm) {
		frappe.new_doc("Stock Entry", {
			stock_entry_type: "Fuel Own Use",
			company: frm.doc.company,
			station: frm.doc.station,
			fms_forecourt_shift: frm.docname,
		});
	},

	cash_counts_add(frm, cdt, cdn) {
		frappe.model.set_value(
			cdt,
			cdn,
			"currency",
			frappe.get_doc(":Company", frm.doc.company)?.default_currency
		);
	},
});

// ---- Live calculation: the server recalculates unsaved edits; nothing is written ----

function preview_on(doctype, fields) {
	frappe.ui.form.on(
		doctype,
		Object.fromEntries(fields.map((field) => [field, (frm) => schedule_preview(frm)]))
	);
}

preview_on("Shift Meter Reading", [
	"closing_elec_cash",
	"closing_elec_meter",
	"closing_man_meter",
	"rollover_elec_cash",
	"rollover_elec_meter",
	"rollover_man_meter",
	"test_volume_l",
]);
preview_on("Shift Tank Dip", ["dip_mm", "dip_l", "water_mm", "water_l"]);
preview_on("Shift Cash Count", ["amount"]);
preview_on("Shift Collection", ["amount", "collection_type"]);
preview_on("Shift Credit Sale", ["qty", "amount"]);
preview_on("Shift Item Sale", ["qty", "rate"]);

function schedule_preview(frm) {
	clearTimeout(frm.preview_timer);
	frm.preview_timer = setTimeout(() => run_preview(frm), 600);
}

function run_preview(frm) {
	if (!is_draft(frm)) return;
	const name = frm.docname;
	frappe.call({
		method: `${SHIFT_METHOD}.preview`,
		args: { shift_name: name, doc: JSON.stringify(frm.doc) },
		callback(r) {
			if (r.message && frm.docname === name && is_draft(frm)) apply_preview(frm, r.message);
		},
	});
}

function apply_preview(frm, data) {
	if (data.errors) {
		render_readiness(frm, {
			state: "Blocked",
			items: data.errors.map((message) => ({ message: frappe.utils.html2text(message) })),
		});
		return;
	}
	// Values are assigned directly so a preview does not mark the form as changed.
	for (const [field, value] of Object.entries(data)) {
		if (field.startsWith("total_") && frm.doc[field] !== value) {
			frm.doc[field] = value;
			frm.refresh_field(field);
		}
	}
	for (const [table, rows] of Object.entries(data.rows || {})) {
		let changed = false;
		for (const row of frm.doc[table] || []) {
			for (const [field, value] of Object.entries(rows[row.name] || {})) {
				// The meter flag is set on entry, not by the server.
				if (table === "meter_readings" && field === "flag") continue;
				if (row[field] !== value) {
					row[field] = value;
					changed = true;
				}
			}
		}
		if (changed) frm.refresh_field(table);
	}
	if (data.readiness) render_readiness(frm, data.readiness);
}

// ---- Close readiness: the list of failed gates has no native field type ----

function load_readiness(frm) {
	const name = frm.docname;
	frappe
		.xcall("forecourt.forecourt_shift.readiness.get_close_readiness", { shift_name: name })
		.then((data) => frm.docname === name && render_readiness(frm, data));
}

function render_readiness(frm, data) {
	const esc = frappe.utils.escape_html;
	const [label, colour] = forecourt.shift.readiness(data.state);
	frm.readiness_codes = (data.items || []).map((item) => item.code);
	const items = (data.items || [])
		.map((item) => `<li>${esc(item.message)} ${esc(item.fix || "")}</li>`)
		.join("");
	frm.get_field("readiness_html").$wrapper.html(
		`<span class="indicator-pill ${colour}">${label}</span><ul class="mt-2">${items}</ul>`
	);
}

// ---- Grid rows ----

frappe.ui.form.on("Shift Meter Reading", {
	closing_elec_cash: set_meter_flag,
	closing_elec_meter: set_meter_flag,
	closing_man_meter: set_meter_flag,
	view_history(frm, cdt, cdn) {
		frappe.set_route("query-report", "Meter Movement", {
			nozzle: locals[cdt][cdn].nozzle,
			from_date: frappe.datetime.add_days(frappe.datetime.nowdate(), -30),
			to_date: frappe.datetime.nowdate(),
		});
	},
});

function set_meter_flag(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	const closing = flt(row.closing_elec_cash);
	let flag = __("OK");
	if (!closing && !row.rollover_elec_cash) flag = __("Missing");
	else if (closing < flt(row.opening_elec_cash) && !row.rollover_elec_cash)
		flag = __("Below opening");
	else if (row.drift_breach) flag = __("Drift");
	frappe.model.set_value(cdt, cdn, "flag", flag);
}

frappe.ui.form.on("Shift Cashier", {
	resolve(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		const values = {
			resolution_for: "Cashier",
			cashier: row.cashier,
			amount: Math.abs(flt(row.difference)),
			action: flt(row.difference) < 0 ? "Charge to cashier" : "Record excess",
		};
		if ((frm.readiness_codes || []).includes("FMS-S108")) {
			values.action = "";
			frappe.msgprint(
				__(
					"Credit litres exceed metered litres (FMS-S108). Check the meter readings before recording this difference as excess or shortage."
				)
			);
		}
		forecourt.shift.open_new_row(frm, "resolutions", values);
	},
});

frappe.ui.form.on("Shift Tank Dip", {
	resolve(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		forecourt.shift.open_new_row(frm, "resolutions", {
			resolution_for: "Tank",
			tank: row.tank,
			action: "Accept variance",
			volume_l: row.variance_l,
		});
	},
});

// ---- Form buttons ----

function add_actions(frm) {
	const can_write = frm.perm[0]?.write;

	if (is_entry(frm) && can_write) {
		frm.add_custom_button(__("Reconcile"), () => reconcile(frm)).addClass("btn-primary");
		frm.add_custom_button(
			__("Import Transactions"),
			() => import_transactions(frm),
			__("Tools")
		);
		if (frappe.model.can_read("Payment Feed Entry"))
			frm.add_custom_button(__("Refresh Feeds"), () => refresh_feeds(frm), __("Tools"));
	}
	if (frm.doc.status === "Reconciled" && frm.perm[0]?.submit) {
		frm.add_custom_button(__("Close Shift"), () => close_shift(frm)).addClass("btn-primary");
	}
	if (forecourt.shift.can_abandon()) {
		frm.add_custom_button(__("Abandon Draft"), () => abandon(frm), __("Tools"));
	}

	const { station, company } = frm.doc;
	const create = (label, doctype, values) => {
		if (!frappe.model.can_create(doctype)) return;
		frm.add_custom_button(label, () => frappe.new_doc(doctype, values), __("Create"));
	};
	create(__("Fuel Delivery"), "Purchase Receipt", {
		company,
		station,
		fms_forecourt_shift: frm.docname,
	});
	create(__("Spot Dip"), "Tank Dip", { station });
	create(__("Incident"), "Forecourt Incident", { station, shift: frm.docname });
	if (is_entry(frm) && frappe.model.can_create("Sales Invoice")) {
		frm.add_custom_button(__("Service Invoice"), () => service_invoice(frm), __("Create"));
	}
}

const save_if_dirty = (frm) => (frm.is_dirty() ? frm.save() : Promise.resolve());

async function run(frm, action) {
	await save_if_dirty(frm);
	await action(() => frm.reload_doc());
}

const reconcile = (frm) => run(frm, (done) => forecourt.shift.reconcile(frm.docname).then(done));
const refresh_feeds = (frm) =>
	run(frm, (done) => forecourt.shift.refresh_feeds(frm.docname).then(done));
const close_shift = (frm) => run(frm, (done) => forecourt.shift.close(frm.doc, done));
const abandon = (frm) => forecourt.shift.abandon(frm.docname, () => frm.reload_doc());
const import_transactions = (frm) =>
	run(frm, (done) => forecourt.shift.import_statement(frm.docname, done));
const service_invoice = (frm) =>
	run(frm, (done) => forecourt.shift.service_invoice(frm.docname, done));

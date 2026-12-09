// Shift actions and the page shell shared by the Forecourt Shift form and list, the Overview page
// and the Shift Entry page. Every figure comes from the server; nothing is calculated here.

frappe.provide("forecourt.shift");

const SHIFT = "Forecourt Shift";
const SHIFT_METHOD = "forecourt.forecourt_shift.doctype.forecourt_shift.forecourt_shift";
const STATUS_COLOURS = {
	Open: "orange",
	Counting: "yellow",
	Reconciled: "blue",
	"Pending Approval": "purple",
	Closing: "blue",
	Closed: "green",
	Corrected: "gray",
	Abandoned: "red",
};
const READINESS = {
	Blocked: [__("Blocked"), "red"],
	Waiting: [__("Waiting for Approval"), "yellow"],
	Attention: [__("Attention"), "orange"],
	Ready: [__("Ready to Close"), "green"],
};
const CLOSE_TOTALS = [
	"total_fuel_volume",
	"total_fuel_amount",
	"total_cash",
	"total_mobile",
	"total_card",
	"total_credit",
	"total_expenses",
	"total_difference",
];

// Read-only dialog fields for stored values, labelled and formatted by the DocType.
function read_only_fields(doctype, doc, fieldnames) {
	return fieldnames.map((fieldname) => {
		const { label, fieldtype, options } = frappe.meta.get_docfield(doctype, fieldname);
		const value = doc[fieldname];
		return { fieldname, label: __(label), fieldtype, options, read_only: 1, default: value };
	});
}

Object.assign(forecourt.shift, {
	read_only_fields,

	indicator: (status) => [__(status), STATUS_COLOURS[status] || "gray"],

	readiness: (state) => READINESS[state] || [__(state), "gray"],

	can_abandon: () =>
		frappe.user.has_role([
			"Station Manager",
			"Area Manager",
			"Forecourt Director",
			"Forecourt Administrator",
			"System Manager",
		]),

	// create_shift runs the FMS-S116, S118 and S119 checks, so the native quick entry is not used.
	new_shift(station, done) {
		const dialog = new frappe.ui.Dialog({
			title: __("New Shift"),
			fields: [
				{
					fieldname: "station",
					fieldtype: "Link",
					options: "Station",
					label: __("Station"),
					reqd: 1,
					default: station || frappe.boot.fms_user_station,
					onchange: () => load_defaults(),
				},
				{
					fieldname: "shift_template",
					fieldtype: "Link",
					options: "Forecourt Shift Template",
					label: __("Shift Template"),
					reqd: 1,
					get_query: () => ({
						filters: { station: dialog.get_value("station") || "", active: 1 },
					}),
				},
				{ fieldname: "shift_date", fieldtype: "Date", label: __("Shift Date"), reqd: 1 },
			],
			primary_action_label: __("Create"),
			primary_action(values) {
				frappe.call({
					method: "forecourt.forecourt_shift.create.create_shift",
					args: values,
					btn: dialog.get_primary_btn(),
					freeze: true,
					callback(r) {
						dialog.hide();
						if (done) done(r.message.shift);
						else frappe.set_route("Form", SHIFT, r.message.shift);
					},
				});
			},
		});

		let loaded_for = null;
		async function load_defaults() {
			const selected = dialog.get_value("station");
			if (!selected || selected === loaded_for) return;
			loaded_for = selected;
			const d = await frappe.xcall(
				"forecourt.forecourt_shift.create.get_new_shift_defaults",
				{ station: selected }
			);
			if (dialog.get_value("station") !== selected) return;
			dialog.set_values({
				shift_template: d.next_template || "",
				shift_date: d.next_date || "",
			});
			dialog.set_df_property(
				"shift_date",
				"description",
				frappe.utils.escape_html(d.draft_message || d.previous_shift_label || "")
			);
		}

		dialog.show();
		load_defaults();
	},

	async reconcile(name) {
		const status = await frappe.xcall(`${SHIFT_METHOD}.reconcile`, { shift_name: name });
		frappe.show_alert({
			message: __("Shift is now {0}", [__(status)]),
			indicator: status === "Reconciled" ? "green" : "orange",
		});
	},

	close(doc, done) {
		const fields = read_only_fields(SHIFT, doc, CLOSE_TOTALS);
		fields.splice(4, 0, { fieldtype: "Column Break" });
		const dialog = new frappe.ui.Dialog({
			title: __("Close Shift"),
			fields,
			primary_action_label: __("Close and Post"),
			primary_action() {
				frappe.call({
					method: "forecourt.forecourt_shift.close.close_shift",
					args: { shift_name: doc.name },
					btn: dialog.get_primary_btn(),
					freeze: true,
					callback(r) {
						dialog.hide();
						if (r.message === "submitted") {
							frappe.confirm(__("Shift closed. Open the next shift?"), () =>
								forecourt.shift.new_shift(doc.station)
							);
						} else {
							frappe.show_alert(__("Closing in background…"));
						}
						done();
					},
				});
			},
		});
		dialog.show();
	},

	abandon(name, done) {
		frappe.prompt(
			{
				fieldname: "reason",
				fieldtype: "Small Text",
				label: __("Reason"),
				reqd: 1,
				description: __(
					"Nothing is deleted. The shift is locked and stops blocking new shifts."
				),
			},
			({ reason }) =>
				frappe
					.xcall(`${SHIFT_METHOD}.abandon_draft`, { shift_name: name, reason })
					.then(done),
			__("Abandon draft shift {0}?", [name]),
			__("Abandon")
		);
	},

	async refresh_feeds(name) {
		const r = await frappe.xcall("run_doc_method", {
			dt: SHIFT,
			dn: name,
			method: "refresh_feeds",
		});
		frappe.show_alert(__("{0} feed transaction(s) added", [r?.created || 0]));
	},

	import_statement(name, done) {
		frappe.prompt(
			[
				{
					fieldname: "provider",
					fieldtype: "Link",
					label: __("Payment Provider"),
					options: "Payment Provider",
					reqd: 1,
				},
				{ fieldname: "file", fieldtype: "Attach", label: __("Statement File"), reqd: 1 },
			],
			async ({ provider, file }) => {
				const m = await frappe.xcall(
					"forecourt.forecourt_integrations.statement_import.run_for_shift",
					{ shift: name, provider, file_url: file }
				);
				frappe.msgprint({
					title: __("Import Complete"),
					message: __("Read: {0} · Created: {1} · Duplicate: {2} · Rejected: {3}", [
						m.rows_read,
						m.rows_created,
						m.rows_duplicate,
						m.rows_rejected,
					]),
					indicator: m.rows_rejected ? "orange" : "green",
				});
				done();
			},
			__("Import Transactions"),
			__("Import")
		);
	},

	// The server builds this invoice because the Sales Invoice form needs a POS Profile to take
	// the cash payment, and the cash must go to the station till account.
	async service_invoice(name, done) {
		const form = await frappe.xcall("forecourt.api.sales_cash.get_service_form", {
			shift: name,
		});
		const rates = Object.fromEntries(form.items.map((i) => [i.name, i.standard_rate]));
		const dialog = new frappe.ui.Dialog({
			title: __("Service Invoice"),
			size: "large",
			fields: [
				{
					fieldname: "cashier",
					fieldtype: "Select",
					options: form.cashiers,
					label: __("Cashier"),
					reqd: 1,
				},
				{ fieldtype: "Column Break" },
				{ fieldname: "vehicle", fieldtype: "Data", label: __("Vehicle") },
				{ fieldname: "driver", fieldtype: "Data", label: __("Driver") },
				{ fieldtype: "Section Break" },
				{
					fieldname: "items",
					fieldtype: "Table",
					label: __("Services"),
					reqd: 1,
					data: [],
					fields: [
						{
							fieldname: "item_code",
							fieldtype: "Link",
							options: "Item",
							label: __("Item"),
							in_list_view: 1,
							reqd: 1,
							get_query: () => ({
								filters: {
									disabled: 0,
									is_sales_item: 1,
									is_stock_item: 0,
									fms_is_fuel: 0,
								},
							}),
							onchange() {
								const row = this.doc;
								if (!row || row.rate || !rates[row.item_code]) return;
								row.rate = rates[row.item_code];
								dialog.get_field("items").grid.refresh();
							},
						},
						{
							fieldname: "qty",
							fieldtype: "Float",
							label: __("Qty"),
							in_list_view: 1,
							default: 1,
						},
						{
							fieldname: "rate",
							fieldtype: "Currency",
							label: __("Rate"),
							in_list_view: 1,
							reqd: 1,
						},
					],
				},
			],
			primary_action_label: __("Create"),
			primary_action(values) {
				frappe.call({
					method: "forecourt.forecourt_shift.service_invoice.create_service_invoice",
					args: { shift: name, ...values },
					btn: dialog.get_primary_btn(),
					freeze: true,
					callback(r) {
						dialog.hide();
						frappe.show_alert(__("Sales Invoice {0} created", [r.message.name]));
						done();
					},
				});
			},
		});
		dialog.show();
	},

	// Open the shift form on a table, with a new row when the user may edit the form.
	open_form(name, table) {
		frappe.route_hooks.after_load = (frm) => {
			if (table && frm.perm[0]?.write) forecourt.shift.open_new_row(frm, table, {});
			else if (table) frm.scroll_to_field(table, false);
		};
		frappe.set_route("Form", SHIFT, name);
	},

	open_new_row(frm, table, values) {
		frappe.ui.form.get_open_grid_form()?.hide_form();
		const row = frm.add_child(table, values);
		frm.dirty();
		frm.refresh_field(table);
		frm.scroll_to_field(table);
		frm.get_field(table).grid.get_row(row.name).toggle_view(true);
	},
});

forecourt.ui.open_entry = (view) => frappe.set_route("shift-entry", { view });

// The station and shift last shown, so moving between screens keeps the same shift.
const current = { station: null, shift: null };

// Page shell: station and shift selectors, status indicator, shift line and the loaded data.
// `data` is the get_shift_workspace response; `doc` is the stored Forecourt Shift.
forecourt.shift.Page = class ShiftPage {
	constructor(wrapper, title, { allow_all = false } = {}) {
		this.allow_all = allow_all;
		this.ui = forecourt.ui;
		this.page = frappe.ui.make_app_page({ parent: wrapper, title, single_column: true });
		this.body = $('<div class="p-3"></div>').appendTo(this.page.main);
		this.ready = this.setup();
	}

	async setup() {
		this.scope = await this.ui.scope(this.page, {
			allowAll: this.allow_all,
			onChange: () => {
				Object.assign(current, { station: this.scope.station, shift: null });
				this.load();
			},
		});
		this.shift_field = this.ui.shiftField(this.page, () => {
			current.shift = this.shift_field.shift;
			this.load();
		});
		this.setup_fields?.();
	}

	async refresh() {
		await this.ready;
		const { info } = this.scope;
		if (!info.stations.length) {
			this.body.html(
				this.ui.empty(
					__(
						"You have no station assigned. Ask an administrator to give you station access."
					)
				)
			);
			return;
		}
		if (info.stations.some((s) => s.name === current.station)) {
			this.scope.station = current.station;
			this.page.fields_dict.station?.set_value(current.station);
		}
		return this.load();
	}

	async load() {
		const request = (this.request = {});
		await frappe.model.with_doctype(SHIFT);
		const data = await frappe.xcall("forecourt.api.shift_workspace.get_shift_workspace", {
			station: this.scope.station,
			shift: current.shift,
			documents: 0,
		});
		const doc = data.shift && (await frappe.db.get_doc(SHIFT, data.shift.name));
		if (request !== this.request) return;
		this.data = data;
		this.doc = doc;
		this.names = Object.fromEntries(
			(data.cashiers || []).map((c) => [c.cashier, c.cashier_name || c.cashier])
		);
		this.shift_field.set(data.shifts, doc?.name);
		this.page.clear_actions();
		this.page.clear_menu();
		if (doc) this.page.set_indicator(...forecourt.shift.indicator(doc.status));
		else this.page.clear_indicator();
		this.body.empty();
		this.shift_line();
		this.render();
	}

	has_open_shift() {
		return this.data.shifts.some((s) => s.docstatus === 0);
	}

	create_shift() {
		forecourt.shift.new_shift(this.scope.station, (name) => {
			Object.assign(current, { station: this.scope.station, shift: name });
			this.load();
		});
	}

	shift_line() {
		const { doc, data } = this;
		if (!this.has_open_shift()) {
			$(`<div class="alert alert-info">${__("No shift is open.")} </div>`)
				.append(
					frappe.model.can_create(SHIFT)
						? $(
								`<button class="btn btn-primary btn-sm">${__(
									"Create Shift"
								)}</button>`
						  ).on("click", () => this.create_shift())
						: ""
				)
				.appendTo(this.body);
		}
		if (!doc) return;
		const time = (value) => frappe.datetime.str_to_user(value);
		const previous = doc.previous_shift
			? ` · ${__("Previous shift")}: ${frappe.utils.get_form_link(
					SHIFT,
					doc.previous_shift,
					true
			  )}`
			: "";
		this.body.append(
			`<p class="text-muted">${this.ui.esc(doc.shift_template)} · ${time(
				doc.shift_start
			)} – ${time(doc.shift_end)}${previous}</p>`
		);
		if (!data.shift.editable) {
			const reason = ["Open", "Counting"].includes(doc.status)
				? __("You can read this shift but not change it.")
				: __("Read-only: the shift is {0}.", [__(doc.status)]);
			this.body.append(`<p class="text-muted">${reason}</p>`);
		}
	}

	cashier_options() {
		return this.doc.cashiers.map((c) => ({ value: c.cashier, label: this.names[c.cashier] }));
	}

	format(df, row) {
		const value = row[df.fieldname];
		if (value == null || value === "") return "";
		if (this.names[value] && df.options === "Employee") return this.ui.esc(this.names[value]);
		if (df.fieldtype === "Currency") return this.ui.money(value, this.data.currency);
		return frappe.format(value, df, { inline: 1 }, row);
	}

	// All stored fields of one child row, read-only.
	row_details(row, title) {
		const fields = frappe
			.get_meta(row.doctype)
			.fields.filter(
				(df) => !df.hidden && !frappe.model.no_value_type.includes(df.fieldtype)
			)
			.map((df) => df.fieldname);
		const dialog_fields = read_only_fields(row.doctype, row, fields);
		dialog_fields.splice(Math.ceil(fields.length / 2), 0, { fieldtype: "Column Break" });
		new frappe.ui.Dialog({ title, size: "large", fields: dialog_fields }).show();
	}
};

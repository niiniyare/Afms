frappe.pages["forecourt-sales-cash"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Sales & Cash"),
		single_column: true,
	});
	wrapper.forecourt_sales_cash = new ForecourtSalesCash(page);
};

frappe.pages["forecourt-sales-cash"].on_page_show = function (wrapper) {
	wrapper.forecourt_sales_cash && wrapper.forecourt_sales_cash.refresh();
};

class ForecourtSalesCash {
	constructor(page) {
		this.page = page;
		this.ui = forecourt.ui;
		this.shift = null;
		this.body = $(
			'<div class="forecourt-sales-cash" style="padding: 0 var(--padding-md)"></div>'
		).appendTo(page.main);
		this.ready = this.setup();
	}

	async setup() {
		this.scope = await this.ui.scope(this.page, {
			allowAll: false,
			onChange: () => {
				this.shift = null;
				this.refresh();
			},
		});
		this.shift_state = this.ui.shiftField(this.page, () => {
			this.shift = this.shift_state.shift;
			this.refresh();
		});
		this.page.set_secondary_action(__("Refresh"), () => this.refresh(), "refresh");
		await this.load();
	}

	async refresh() {
		if (this.ready) await this.ready;
		return this.load();
	}

	async load() {
		if (!this.scope || !this.scope.info.stations.length) {
			this.body.html(
				this.ui.empty(
					__(
						"You have no station assigned. Ask an administrator to give you station access."
					)
				)
			);
			return;
		}
		this.data = await frappe.xcall("forecourt.api.sales_cash.get_sales_cash", {
			station: this.scope.station,
			shift: this.shift,
		});
		this.shift = this.data.shift ? this.data.shift.name : null;
		this.shift_state.set(this.data.shifts, this.shift);
		this.render();
	}

	render() {
		const d = this.data;
		const ui = this.ui;
		this.links = new ui.Links();
		this.page.set_title(`${__("Sales & Cash")} · ${d.station.station_name}`);
		if (!d.shift) {
			this.body.html(
				ui.section(
					__("Shift"),
					ui.empty(
						__("There is no shift at this station yet. Start one from Operations.")
					)
				)
			);
			return;
		}
		const s = d.shift;
		const colour = { Draft: "orange", Posted: "green", Cancelled: "red" }[s.state] || "grey";
		const context = `<div class="text-muted small" style="margin-bottom:var(--margin-md)">
			${ui.esc(d.station.station_name)} · ${this.links.html(s.name, d.links.form)}
			· ${ui.esc(s.shift_date)} · ${ui.pill(s.state_label, colour)}
			${ui.pill(s.status, "grey")}
			${s.editable ? "" : ` · ${ui.esc(__("Read only"))}`}</div>`;
		this.body.html(
			context +
				this.state_banner(s) +
				this.summary(d) +
				this.service_invoices(d) +
				this.collections(d) +
				this.receipts_floats(d) +
				this.payments(d) +
				this.cashiers(d)
		);
		this.links.bind(this.body);
		this.body.find("[data-act='service-invoice']").on("click", () => this.service_dialog());
	}

	money(value) {
		return this.ui.money(value, this.data.currency);
	}

	state_banner(s) {
		const ui = this.ui;
		if (s.state === "Posted") return "";
		if (s.state === "Cancelled")
			return `<div class="alert alert-danger">${ui.esc(
				__("This shift is cancelled. Nothing here was posted.")
			)}</div>`;
		const missing = s.missing_count
			? `<ul class="small mb-0">${s.missing.map((m) => `<li>${ui.esc(m)}</li>`).join("")}${
					s.missing_count > s.missing.length
						? `<li>${ui.esc(
								__("{0} more", [s.missing_count - s.missing.length])
						  )}</li>`
						: ""
			  }</ul>`
			: "";
		return `<div class="alert alert-warning" style="margin-bottom:var(--margin-md)">
			<b>${ui.esc(__("Draft shift: figures are provisional and are not posted."))}</b>
			${ui.esc(
				__(
					"They are working numbers and change until the shift is reconciled and submitted. Service invoices listed below are already posted."
				)
			)}
			${
				s.incomplete
					? `<div class="small">${ui.esc(__("Still to enter:"))}</div>${missing}`
					: ""
			}</div>`;
	}

	summary(d) {
		const ui = this.ui;
		const sm = d.summary;
		const title = sm.provisional ? __("Sales Summary (provisional)") : __("Sales Summary");
		const card = (label, value) =>
			`<div class="col-sm-6 col-lg"><div class="frappe-card" style="margin-bottom:var(--margin-md)">
				<div class="text-muted small">${ui.esc(label)}</div><h4 class="m-0">${this.money(
				value
			)}</h4></div></div>`;
		return ui.section(
			title,
			`<div class="row">${card(__("Fuel"), sm.fuel)}${card(
				__("Shop items"),
				sm.items
			)}${card(__("Services"), sm.services)}${card(__("Credit"), sm.credit)}${card(
				sm.provisional ? __("Total (provisional)") : __("Total"),
				sm.total
			)}</div>`,
			this.links.html(__("Sales by Shift"), d.links.sales_by_shift)
		);
	}

	service_invoices(d) {
		const ui = this.ui;
		const si = d.service_invoices;
		const action = d.shift.editable
			? `<button class="btn btn-primary btn-xs" data-act="service-invoice">${ui.esc(
					__("New Service Invoice")
			  )}</button>`
			: "";
		const body = si.rows.length
			? ui.table(
					[
						{
							label: __("Invoice"),
							value: (r) =>
								this.links.html(r.name, {
									route: ["Form", "Sales Invoice", r.name],
									options: {},
								}),
						},
						{ label: __("Date"), value: (r) => ui.esc(r.posting_date) },
						{
							label: __("Cashier"),
							value: (r) => ui.esc(r.cashier_name || r.cashier || ""),
						},
						{ label: __("Vehicle"), value: (r) => ui.esc(r.vehicle || "") },
						{ label: __("Driver"), value: (r) => ui.esc(r.driver || "") },
						{ label: __("Total"), align: "right", value: (r) => this.money(r.total) },
					],
					si.rows,
					["", "", "", "", "", this.money(si.total)]
			  )
			: ui.empty(__("No service invoices on this shift."));
		return ui.section(__("Service Invoices"), body, action);
	}

	collections(d) {
		const ui = this.ui;
		const c = d.collections;
		const label = {
			"Mobile Money": __("Mobile Money"),
			Card: __("Card"),
			Voucher: __("Voucher"),
			"Debt Receipt": __("Debt Receipt"),
		};
		const body = c.rows.length
			? ui.table(
					[
						{ label: __("Type"), value: (r) => ui.esc(label[r.type] || r.type) },
						{
							label: __("Cashier"),
							value: (r) => ui.esc(r.cashier_name || r.cashier || ""),
						},
						{
							label: __("Provider / Mode"),
							value: (r) => ui.esc(r.provider || r.mode_of_payment || ""),
						},
						{ label: __("Reference"), value: (r) => ui.esc(r.reference || "") },
						{ label: __("Customer"), value: (r) => ui.esc(r.customer || "") },
						{
							label: __("Payment Entry"),
							value: (r) =>
								r.payment_entry
									? this.links.html(r.payment_entry, {
											route: ["Form", "Payment Entry", r.payment_entry],
											options: {},
									  })
									: "",
						},
						{
							label: __("Amount"),
							align: "right",
							value: (r) => this.money(r.amount),
						},
					],
					c.rows
			  )
			: ui.empty(__("No collections recorded on this shift."));
		const totals = Object.keys(c.totals)
			.map(
				(k) =>
					`<span style="margin-right:var(--margin-md)">${ui.esc(
						label[k] || k
					)}: <b>${this.money(c.totals[k])}</b></span>`
			)
			.join("");
		return ui.section(
			__("Collections"),
			`<div class="small" style="margin-bottom:var(--margin-sm)">${totals}</div>${body}`
		);
	}

	receipts_floats(d) {
		const ui = this.ui;
		const rf = d.receipts_floats;
		const floats = rf.floats.length
			? ui.table(
					[
						{
							label: __("Cashier"),
							value: (r) => ui.esc(r.cashier_name || r.cashier || ""),
						},
						{
							label: __("Opening float"),
							align: "right",
							value: (r) => this.money(r.float_amount),
						},
					],
					rf.floats
			  )
			: ui.empty(__("No cashiers on this shift."));
		const receipts = rf.debt_receipts.length
			? ui.table(
					[
						{ label: __("Customer"), value: (r) => ui.esc(r.customer || "") },
						{ label: __("Paid by"), value: (r) => ui.esc(r.paid_by) },
						{ label: __("Reference"), value: (r) => ui.esc(r.reference || "") },
						{
							label: __("Amount"),
							align: "right",
							value: (r) => this.money(r.amount),
						},
					],
					rf.debt_receipts
			  )
			: ui.empty(__("No customer debt receipts."));
		return ui.section(
			__("Receipts & Floats"),
			`<h6>${ui.esc(__("Floats"))}</h6>${floats}<h6>${ui.esc(
				__("Debt receipts")
			)}</h6>${receipts}`
		);
	}

	payments(d) {
		const ui = this.ui;
		const p = d.payments;
		const cols = [
			{ label: __("Cashier"), value: (r) => ui.esc(r.cashier_name || r.cashier || "") },
			{ label: __("Reference"), value: (r) => ui.esc(r.reference || "") },
			{ label: __("Amount"), align: "right", value: (r) => this.money(r.amount) },
		];
		const expenses = p.expenses.length
			? ui.table(
					[
						{ label: __("Expense type"), value: (r) => ui.esc(r.expense_type || "") },
						...cols,
					],
					p.expenses,
					["", "", "", this.money(p.expenses_total)]
			  )
			: ui.empty(__("No expenses paid from the till."));
		const drops = p.drops.length
			? ui.table(cols, p.drops, ["", "", this.money(p.drops_total)])
			: ui.empty(__("No drops to the safe."));
		return ui.section(
			__("Payments & Expenses"),
			`<h6>${ui.esc(__("Expenses"))}</h6>${expenses}<h6>${ui.esc(
				__("Drops to safe")
			)}</h6>${drops}`,
			this.links.html(__("Station Expense Register"), p.expense_report)
		);
	}

	cashiers(d) {
		const ui = this.ui;
		const rows = d.cashiers;
		if (!rows.length)
			return ui.section(
				__("Cashier Reconciliation"),
				ui.empty(__("No cashiers on this shift."))
			);
		const money = (key) => (r) => this.money(r[key]);
		const diff = (r) => {
			const text = this.money(r.difference);
			if (!r.difference) return text;
			return `<span class="${
				r.resolved ? "text-muted" : "text-danger"
			}">${text}</span> ${ui.pill(
				r.resolved ? __("Resolved") : __("Open"),
				r.resolved ? "green" : "red"
			)}`;
		};
		const sum = (key) => this.money(rows.reduce((t, r) => t + (r[key] || 0), 0));
		const keys = [
			"expected",
			"cash_counted",
			"mobile",
			"card",
			"credit_slips",
			"voucher",
			"receipts",
			"drops",
			"authorised_payments",
			"accounted",
			"difference",
		];
		const body = ui.table(
			[
				{ label: __("Cashier"), value: (r) => ui.esc(r.cashier_name || r.cashier) },
				{ label: __("Expected"), align: "right", value: money("expected") },
				{ label: __("Cash counted"), align: "right", value: money("cash_counted") },
				{ label: __("Mobile"), align: "right", value: money("mobile") },
				{ label: __("Card"), align: "right", value: money("card") },
				{ label: __("Credit slips"), align: "right", value: money("credit_slips") },
				{ label: __("Vouchers"), align: "right", value: money("voucher") },
				{ label: __("Receipts"), align: "right", value: money("receipts") },
				{ label: __("Drops"), align: "right", value: money("drops") },
				{
					label: __("Authorised payments"),
					align: "right",
					value: money("authorised_payments"),
				},
				{ label: __("Accounted"), align: "right", value: money("accounted") },
				{ label: __("Difference"), align: "right", value: diff },
			],
			rows,
			[ui.esc(__("Total")), ...keys.map(sum)]
		);
		const resolutions = rows
			.flatMap((r) =>
				r.resolutions.map((x) => ({ ...x, cashier: r.cashier_name || r.cashier }))
			)
			.map(
				(x) =>
					`<li>${ui.esc(x.cashier)}: ${ui.esc(x.action)} ${this.money(x.amount)}${
						x.reason ? " · " + ui.esc(x.reason) : ""
					}${
						x.needs_approval
							? " · " +
							  ui.esc(
									x.approved_by
										? __("Approved by {0}", [x.approved_by])
										: __("Awaiting approval")
							  )
							: ""
					}</li>`
			)
			.join("");
		return ui.section(
			d.shift.provisional
				? __("Cashier Reconciliation (provisional)")
				: __("Cashier Reconciliation"),
			body +
				(resolutions
					? `<h6>${ui.esc(__("Resolutions"))}</h6><ul class="small">${resolutions}</ul>`
					: "")
		);
	}

	async service_dialog() {
		const shift = this.shift;
		const form = await frappe.xcall("forecourt.api.sales_cash.get_service_form", { shift });
		if (!form.can_create) {
			frappe.msgprint(__("This shift is not open for new sales."));
			return;
		}
		if (!form.cashiers.length || !form.items.length) {
			frappe.msgprint(
				!form.cashiers.length
					? __("Add a cashier to the shift first.")
					: __("No service items are set up. Create a non-stock sales item.")
			);
			return;
		}
		const item_map = Object.fromEntries(form.items.map((i) => [i.name, i]));
		const dialog = new frappe.ui.Dialog({
			title: __("New Service Invoice"),
			fields: [
				{
					fieldname: "cashier",
					fieldtype: "Select",
					label: __("Cashier"),
					reqd: 1,
					options: form.cashiers.map((c) => ({ value: c.value, label: c.label })),
					default: form.cashiers[0].value,
				},
				{
					fieldname: "vehicle",
					fieldtype: "Link",
					options: "Customer Vehicle",
					label: __("Vehicle"),
				},
				{ fieldname: "driver", fieldtype: "Data", label: __("Driver") },
				{
					fieldname: "lines",
					fieldtype: "Table",
					label: __("Services"),
					reqd: 1,
					cannot_add_rows: false,
					in_place_edit: true,
					data: [],
					fields: [
						{
							fieldname: "item_code",
							fieldtype: "Link",
							options: "Item",
							label: __("Item"),
							in_list_view: 1,
							reqd: 1,
							columns: 4,
							get_query: () => ({
								filters: {
									disabled: 0,
									is_sales_item: 1,
									is_stock_item: 0,
									fms_is_fuel: 0,
								},
							}),
							change() {
								const row = this.doc;
								const item = item_map[row.item_code];
								if (item && !row.rate) {
									row.rate = item.standard_rate || 0;
									dialog.fields_dict.lines.grid.refresh();
								}
							},
						},
						{
							fieldname: "qty",
							fieldtype: "Float",
							label: __("Qty"),
							in_list_view: 1,
							reqd: 1,
							default: 1,
							columns: 2,
						},
						{
							fieldname: "rate",
							fieldtype: "Currency",
							label: __("Rate"),
							in_list_view: 1,
							reqd: 1,
							columns: 2,
						},
					],
				},
			],
			primary_action_label: __("Create"),
			primary_action: async (values) => {
				const items = (values.lines || [])
					.filter((r) => r.item_code)
					.map((r) => ({ item_code: r.item_code, qty: r.qty, rate: r.rate }));
				if (!items.length) {
					frappe.msgprint(__("Add at least one service line."));
					return;
				}
				dialog.hide();
				const r = await frappe.xcall(
					"forecourt.forecourt_shift.service_invoice.create_service_invoice",
					{
						shift,
						cashier: values.cashier,
						items,
						vehicle: values.vehicle || null,
						driver: values.driver || null,
					}
				);
				frappe.show_alert({
					message: __("Service invoice {0} created.", [r.name || ""]),
					indicator: "green",
				});
				this.refresh();
			},
		});
		dialog.show();
	}
}

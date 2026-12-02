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
		this._activeTab = this._readTabHash() || sessionStorage.getItem("fms_sc_tab") || "credit";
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
		const hashTab = this._readTabHash();
		if (hashTab) this._activeTab = hashTab;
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

		const tabDef = [
			{ id: "credit", label: __("Services & Credit") },
			{ id: "cash", label: __("Cash") },
			{ id: "cards", label: __("Cards") },
			{ id: "mobile", label: __("Mobile Money") },
		];
		const nav = ui.tabNav(tabDef, this._activeTab);

		const tabAction = (content) =>
			`<div class="fc-tab-actions" style="padding:var(--padding-sm) 0;border-top:1px solid var(--border-color);margin-top:var(--margin-md)">${content}</div>`;

		// Credit tab: service invoices button lives inside service_invoices() section header; no separate action bar needed.

		// Cash tab: floats + debt receipts + expenses + drops + cashier reconciliation
		const cashAction = s.editable
			? tabAction(
					`<button class="btn btn-default btn-xs" data-act="add-expense" style="margin-right:4px">${ui.esc(
						__("Add Expense")
					)}</button><button class="btn btn-default btn-xs" data-act="add-drop">${ui.esc(
						__("Add Drop to Safe")
					)}</button> ${this.links.html(
						__("Station Expense Register"),
						d.payments.expense_report
					)}`
			  )
			: "";

		// Cards tab
		const cardsAction = s.editable
			? tabAction(
					`<button class="btn btn-primary btn-xs" data-act="add-card">${ui.esc(
						__("Add Card Collection")
					)}</button>`
			  )
			: "";

		// Mobile Money tab
		const mobileAction = s.editable
			? tabAction(
					`<button class="btn btn-primary btn-xs" data-act="add-mobile">${ui.esc(
						__("Add Mobile Money Collection")
					)}</button>`
			  )
			: "";

		const panels = `<div class="fc-tab-panels">
			<div data-fc-panel="credit">
				${this._credit_sales(d)}
				${this.service_invoices(d)}
			</div>
			<div data-fc-panel="cash" style="display:none">
				${this.receipts_floats(d)}
				${this._cash_collections(d)}
				${this.cashiers(d)}
				${cashAction}
			</div>
			<div data-fc-panel="cards" style="display:none">
				${this._typed_collections(d, "Card")}
				${cardsAction}
			</div>
			<div data-fc-panel="mobile" style="display:none">
				${this._typed_collections(d, "Mobile Money")}
				${mobileAction}
			</div>
		</div>`;

		this.body.html(context + this.state_banner(s) + this.summary(d) + nav + panels);
		this._applyActiveTab();
		this.links.bind(this.body);
		this._bind_actions(d);
	}

	_applyActiveTab() {
		let id = this._activeTab || "credit";
		// Fall back to first tab if hash/stored id doesn't match any panel.
		if (!this.body.find(`[data-fc-panel="${id}"]`).length) {
			id = "credit";
			this._activeTab = id;
		}
		this.body.find("a.fc-tab-link").removeClass("active");
		this.body.find(`[data-fc-tab="${id}"]`).addClass("active");
		this.body.find("[data-fc-panel]").hide();
		this.body.find(`[data-fc-panel="${id}"]`).show();
	}

	_readTabHash() {
		const h = window.location.hash.slice(1);
		return h || null;
	}

	_switchTab(id) {
		this._activeTab = id;
		sessionStorage.setItem("fms_sc_tab", id);
		window.location.hash = id;
		this._applyActiveTab();
	}

	// Cash movements: expenses + drops (physical cash out from till)
	_cash_collections(d) {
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
			__("Expenses"),
			`<h6>${ui.esc(__("Expenses"))}</h6>${expenses}<h6>${ui.esc(
				__("Drops to safe")
			)}</h6>${drops}`
		);
	}

	// Collections filtered to a single type (Card / Mobile Money / Voucher)
	_typed_collections(d, type) {
		const ui = this.ui;
		const rows = (d.collections.rows || []).filter((r) => r.type === type);
		const total = rows.reduce((s, r) => s + (r.amount || 0), 0);
		const label = {
			"Mobile Money": __("Mobile Money"),
			Card: __("Card"),
			Voucher: __("Voucher"),
			"Debt Receipt": __("Debt Receipt"),
		};
		const title = label[type] || type;
		const body = rows.length
			? ui.table(
					[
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
					rows,
					["", "", "", "", "", this.money(total)]
			  )
			: ui.empty(__("No {0} collections on this shift.", [title.toLowerCase()]));
		return ui.section(title, body);
	}

	// Credit fuel sales (Shift Credit Sale rows) — different from service invoices.
	_credit_sales(d) {
		const ui = this.ui;
		const cs = d.credit_sales;
		if (!cs || !cs.rows.length) return "";
		const body = ui.table(
			[
				{ label: __("Cashier"), value: (r) => ui.esc(r.cashier_name || r.cashier || "") },
				{ label: __("Customer"), value: (r) => ui.esc(r.customer || "") },
				{ label: __("Vehicle"), value: (r) => ui.esc(r.vehicle || "") },
				{ label: __("Slip"), value: (r) => ui.esc(r.slip_no || "") },
				{ label: __("Qty (L)"), align: "right", value: (r) => ui.qty(r.qty) },
				{ label: __("Rate"), align: "right", value: (r) => this.money(r.rate) },
				{ label: __("Amount"), align: "right", value: (r) => this.money(r.amount) },
			],
			cs.rows,
			["", "", "", "", "", "", this.money(cs.total)]
		);
		return ui.section(__("Credit Fuel Sales"), body);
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
		const action = d.shift.editable
			? `<button class="btn btn-primary btn-xs" data-act="add-collection">${ui.esc(
					__("Add Collection")
			  )}</button>`
			: "";
		return ui.section(
			__("Collections"),
			`<div class="small" style="margin-bottom:var(--margin-sm)">${totals}</div>${body}`,
			action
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
		const expAction = d.shift.editable
			? `<button class="btn btn-default btn-xs" data-act="add-expense" style="margin-right:4px">${ui.esc(
					__("Add Expense")
			  )}</button><button class="btn btn-default btn-xs" data-act="add-drop">${ui.esc(
					__("Add Drop to Safe")
			  )}</button> `
			: "";
		return ui.section(
			__("Payments & Expenses"),
			`<h6>${ui.esc(__("Expenses"))}</h6>${expenses}<h6>${ui.esc(
				__("Drops to safe")
			)}</h6>${drops}`,
			expAction + this.links.html(__("Station Expense Register"), p.expense_report)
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
		const enterCash = (r) =>
			d.shift.editable
				? `<a href="#" data-act="enter-cash" data-cashier="${ui.esc(r.cashier)}">${ui.esc(
						__("Enter")
				  )}</a>`
				: "";
		// Use count_submitted (backed by a cash_count row) to distinguish "not entered yet" from
		// "explicitly entered as 0.00".  Never infer submission from cash_counted !== 0.
		const cashCountedDisplay = (r) => {
			if (!r.count_submitted) return `<span class="text-muted">${__("Not counted")}</span>`;
			return money("cash_counted")(r);
		};
		const addResolution = (r) =>
			d.shift.editable && r.difference && !r.resolved
				? ` <a href="#" data-act="add-resolution" data-cashier="${ui.esc(
						r.cashier
				  )}" data-diff="${ui.esc(r.difference)}">${ui.esc(__("Resolve"))}</a>`
				: "";
		const body = ui.table(
			[
				{ label: __("Cashier"), value: (r) => ui.esc(r.cashier_name || r.cashier) },
				{ label: __("Expected"), align: "right", value: money("expected") },
				{
					label: __("Cash counted"),
					align: "right",
					value: (r) => cashCountedDisplay(r) + " " + enterCash(r),
				},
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
				{
					label: __("Difference"),
					align: "right",
					value: (r) => diff(r) + addResolution(r),
				},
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

	_bind_actions(d) {
		// Tab switching
		this.body.off("click.sc-tabs").on("click.sc-tabs", "a.fc-tab-link", (e) => {
			e.preventDefault();
			const id = $(e.currentTarget).data("fc-tab");
			if (id !== this._activeTab) this._switchTab(id);
		});

		this.body.off("click.sc").on("click.sc", "[data-act]", (e) => {
			e.preventDefault();
			const el = $(e.currentTarget);
			const act = el.data("act");
			if (act === "service-invoice") this.service_dialog();
			if (act === "add-collection") this.collection_dialog(d);
			if (act === "add-card") this.collection_dialog(d, "Card");
			if (act === "add-mobile") this.collection_dialog(d, "Mobile Money");
			if (act === "add-expense") this.payment_dialog(d, "Expense");
			if (act === "add-drop") this.payment_dialog(d, "Drop");
			if (act === "enter-cash") this.cash_count_dialog(d, el.data("cashier"));
			if (act === "add-resolution")
				this.resolution_dialog(d, el.data("cashier"), el.data("diff"));
		});
	}

	_cashier_options(d) {
		return (d.cashiers || []).map((c) => ({
			value: c.cashier,
			label: c.cashier_name || c.cashier,
		}));
	}

	async collection_dialog(d, defaultType) {
		const cashier_opts = this._cashier_options(d);
		if (!cashier_opts.length) {
			frappe.msgprint(__("Add a cashier to the shift first."));
			return;
		}
		const dialog = new frappe.ui.Dialog({
			title: __("Add Collection"),
			fields: [
				{
					fieldname: "collection_type",
					fieldtype: "Select",
					label: __("Collection Type"),
					reqd: 1,
					options: ["Mobile Money", "Card", "Voucher", "Debt Receipt"],
					default: defaultType || "Mobile Money",
				},
				{
					fieldname: "cashier",
					fieldtype: "Select",
					label: __("Cashier"),
					reqd: 1,
					options: cashier_opts,
					default: cashier_opts[0].value,
				},
				{
					fieldname: "provider",
					fieldtype: "Link",
					options: "Payment Provider",
					label: __("Provider"),
					depends_on: "eval:['Mobile Money'].includes(doc.collection_type)",
				},
				{
					fieldname: "mode_of_payment",
					fieldtype: "Link",
					options: "Mode of Payment",
					label: __("Mode of Payment"),
					depends_on: "eval:['Card', 'Voucher'].includes(doc.collection_type)",
				},
				{
					fieldname: "reference",
					fieldtype: "Data",
					label: __("Reference / Transaction ID"),
				},
				{
					fieldname: "customer",
					fieldtype: "Link",
					options: "Customer",
					label: __("Customer"),
					depends_on: "eval:doc.collection_type == 'Debt Receipt'",
				},
				{
					fieldname: "paid_by",
					fieldtype: "Select",
					label: __("Paid By"),
					options: ["Cash", "Mobile Money", "Card"],
					depends_on: "eval:doc.collection_type == 'Debt Receipt'",
					default: "Cash",
				},
				{ fieldname: "amount", fieldtype: "Currency", label: __("Amount"), reqd: 1 },
			],
			primary_action_label: __("Save"),
			primary_action: async (values) => {
				dialog.disable_primary_action();
				try {
					const result = await frappe.xcall("forecourt.api.sales_cash.add_collection", {
						shift: this.shift,
						values: {
							collection_type: values.collection_type,
							cashier: values.cashier,
							provider: values.provider || null,
							mode_of_payment: values.mode_of_payment || null,
							reference: values.reference || null,
							customer: values.customer || null,
							paid_by: values.paid_by || null,
							amount: values.amount,
						},
					});
					dialog.hide();
					frappe.show_alert({ message: __("Collection recorded"), indicator: "green" });
					this.refresh();
				} catch (err) {
					dialog.enable_primary_action();
				}
			},
		});
		dialog.show();
	}

	async payment_dialog(d, type) {
		const cashier_opts = this._cashier_options(d);
		if (!cashier_opts.length) {
			frappe.msgprint(__("Add a cashier to the shift first."));
			return;
		}
		const is_expense = type === "Expense";
		const fields = [
			{
				fieldname: "cashier",
				fieldtype: "Select",
				label: __("Cashier"),
				reqd: 1,
				options: cashier_opts,
				default: cashier_opts[0].value,
			},
		];
		if (is_expense) {
			fields.push({
				fieldname: "expense_type",
				fieldtype: "Link",
				options: "Expense Type",
				label: __("Expense Type"),
				reqd: 1,
			});
		}
		fields.push(
			{ fieldname: "reference", fieldtype: "Data", label: __("Reference") },
			{
				fieldname: "amount",
				fieldtype: "Currency",
				label: __("Amount"),
				reqd: 1,
				description: is_expense
					? __("Amount paid out from the till.")
					: __("Amount dropped to the safe."),
			}
		);
		const dialog = new frappe.ui.Dialog({
			title: is_expense ? __("Add Expense") : __("Add Drop to Safe"),
			fields,
			primary_action_label: __("Save"),
			primary_action: async (values) => {
				dialog.disable_primary_action();
				try {
					await frappe.xcall("forecourt.api.sales_cash.add_collection", {
						shift: this.shift,
						values: {
							collection_type: type,
							cashier: values.cashier,
							expense_type: values.expense_type || null,
							reference: values.reference || null,
							amount: values.amount,
						},
					});
					dialog.hide();
					frappe.show_alert({
						message: is_expense ? __("Expense recorded") : __("Drop recorded"),
						indicator: "green",
					});
					this.refresh();
				} catch (err) {
					dialog.enable_primary_action();
				}
			},
		});
		dialog.show();
	}

	async cash_count_dialog(d, cashier) {
		const cashier_row = (d.cashiers || []).find((c) => c.cashier === cashier);
		if (!cashier_row) return;
		const name = cashier_row.cashier_name || cashier_row.cashier;
		const dialog = new frappe.ui.Dialog({
			title: __("Enter Counted Cash — {0}", [name]),
			fields: [
				{
					fieldname: "expected_info",
					fieldtype: "HTML",
					options: `<p class="text-muted small">${this.ui.esc(
						__("Expected: {0}", [this.money(cashier_row.expected)])
					)}</p>`,
				},
				{
					fieldname: "cash_counted",
					fieldtype: "Currency",
					label: __("Cash Counted"),
					reqd: 1,
					default: cashier_row.count_submitted ? cashier_row.cash_counted : null,
					description: __("Total physical cash in the till for this cashier."),
				},
			],
			primary_action_label: __("Save"),
			primary_action: async (values) => {
				dialog.disable_primary_action();
				try {
					const result = await frappe.xcall("forecourt.api.sales_cash.save_cash_count", {
						shift: this.shift,
						cashier,
						cash_counted: values.cash_counted,
					});
					dialog.hide();
					frappe.show_alert({ message: __("Cash count saved"), indicator: "green" });
					// Refresh and check whether a resolution is needed.
					await this.refresh();
					const updated = (this.data.cashiers || []).find((c) => c.cashier === cashier);
					if (updated && updated.difference && !updated.resolved) {
						this.resolution_dialog(this.data, cashier, updated.difference);
					}
				} catch (err) {
					dialog.enable_primary_action();
				}
			},
		});
		dialog.show();
	}

	async resolution_dialog(d, cashier, difference) {
		const cashier_row = (d.cashiers || []).find((c) => c.cashier === cashier);
		const name = cashier_row ? cashier_row.cashier_name || cashier_row.cashier : cashier;
		const diff = parseFloat(difference) || 0;
		const is_short = diff < 0;
		const action_opts = is_short
			? [
					{ value: "Charge to cashier", label: __("Charge to cashier") },
					{ value: "Write off", label: __("Write off") },
			  ]
			: [{ value: "Record excess", label: __("Record excess") }];
		const dialog = new frappe.ui.Dialog({
			title: __("Record Resolution — {0}", [name]),
			fields: [
				{
					fieldname: "diff_info",
					fieldtype: "HTML",
					options: `<div class="alert ${
						is_short ? "alert-warning" : "alert-info"
					} small">${this.ui.esc(__("Difference: {0}", [this.money(diff)]))}</div>`,
				},
				{
					fieldname: "action",
					fieldtype: "Select",
					label: __("Action"),
					reqd: 1,
					options: action_opts,
					default: action_opts[0].value,
				},
				{
					fieldname: "amount",
					fieldtype: "Currency",
					label: __("Amount"),
					reqd: 1,
					default: Math.abs(diff),
					description: __(
						"Amount to resolve. Must equal the difference to mark as resolved."
					),
				},
				{
					fieldname: "reason",
					fieldtype: "Link",
					options: "Variance Reason",
					label: __("Reason"),
					reqd: 1,
				},
				{ fieldname: "note", fieldtype: "Small Text", label: __("Note") },
			],
			primary_action_label: __("Save"),
			primary_action: async (values) => {
				dialog.disable_primary_action();
				try {
					await frappe.xcall("forecourt.api.sales_cash.add_resolution", {
						shift: this.shift,
						values: {
							resolution_for: "Cashier",
							cashier,
							action: values.action,
							amount: values.amount,
							reason: values.reason,
							note: values.note || null,
						},
					});
					dialog.hide();
					frappe.show_alert({ message: __("Resolution recorded"), indicator: "green" });
					this.refresh();
				} catch (err) {
					dialog.enable_primary_action();
				}
			},
		});
		dialog.show();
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
				dialog.disable_primary_action();
				try {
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
					dialog.hide();
					frappe.show_alert({
						message: __("Service invoice {0} created.", [r.name || ""]),
						indicator: "green",
					});
					this.refresh();
				} catch (err) {
					dialog.enable_primary_action();
				}
			},
		});
		dialog.show();
	}
}

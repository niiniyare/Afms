frappe.pages["forecourt-overview"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Overview"),
		single_column: true,
	});
	wrapper.forecourt_overview = new ForecourtOverview(page);
};

frappe.pages["forecourt-overview"].on_page_show = function (wrapper) {
	wrapper.forecourt_overview && wrapper.forecourt_overview.refresh();
};

class ForecourtOverview {
	constructor(page) {
		this.page = page;
		this.ui = forecourt.ui;
		this.period = "Today";
		this._activeTab = "shifts";
		this.body = $(
			'<div class="forecourt-overview" style="padding: 0 var(--padding-md)"></div>'
		).appendTo(page.main);
		this.ready = this.setup();
	}

	async setup() {
		const scope = await this.ui.scope(this.page, {
			allowAll: true,
			onChange: () => this.refresh(),
		});
		this.scope = scope;
		this.period_field = this.page.add_field({
			fieldname: "period",
			label: __("Period"),
			fieldtype: "Select",
			options: ["Today", "This week", "This month", "Custom"].join("\n"),
			default: this.period,
			change: () => {
				this.period = this.period_field.get_value();
				this.toggle_custom();
				if (this.period !== "Custom") this.refresh();
			},
		});
		this.from_field = this.page.add_field({
			fieldname: "from_date",
			label: __("From"),
			fieldtype: "Date",
			change: () => this.custom_ready() && this.refresh(),
		});
		this.to_field = this.page.add_field({
			fieldname: "to_date",
			label: __("To"),
			fieldtype: "Date",
			change: () => this.custom_ready() && this.refresh(),
		});
		this.toggle_custom();
		this.page.set_secondary_action(__("Refresh"), () => this.refresh(), "refresh");
		await this.load();
	}

	toggle_custom() {
		const custom = this.period === "Custom";
		this.from_field.$wrapper.toggle(custom);
		this.to_field.$wrapper.toggle(custom);
	}

	custom_ready() {
		if (this.period !== "Custom") return false;
		const from = this.from_field.get_value();
		const to = this.to_field.get_value();
		if (!from || !to) return false;
		if (from > to) {
			frappe.show_alert({
				message: __("The start date is after the end date."),
				indicator: "orange",
			});
			return false;
		}
		return true;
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
		const ui = this.ui;
		let data;
		try {
			data = await frappe.xcall("forecourt.api.overview.get_overview", {
				station: this.scope.station,
				period: this.period,
				from_date: this.period === "Custom" ? this.from_field.get_value() : null,
				to_date: this.period === "Custom" ? this.to_field.get_value() : null,
			});
		} catch (e) {
			return;
		}
		this.links = new ui.Links();

		const salesParts = [];
		data.companies.forEach((c) => salesParts.push(this.company(c, data)));

		const alertsParts = [this.alerts(data.alerts), this.fuel_loss(data.fuel_loss)];

		const tabs = [
			{ id: "shifts", label: __("Shifts") },
			{ id: "sales", label: __("Sales") },
			{ id: "alerts", label: __("Alerts & Fuel") },
		];
		const nav = ui.tabNav(tabs, this._activeTab);
		const panels = `
			<div data-fc-panel="shifts">${this.shifts(data.shifts)}</div>
			<div data-fc-panel="sales">${salesParts.join("")}</div>
			<div data-fc-panel="alerts">${alertsParts.join("")}</div>`;

		this.body.html(nav + `<div class="fc-tab-panels">${panels}</div>`);
		this._applyActiveTab();
		this.links.bind(this.body);
		this.body.find("[data-new-shift]").on("click", (e) => {
			ui.newShiftDialog($(e.currentTarget).data("new-shift"), (name) =>
				frappe.set_route("Form", "Forecourt Shift", name)
			);
		});
		this.body.off("click.ov-tabs").on("click.ov-tabs", "a.fc-tab-link", (e) => {
			e.preventDefault();
			this._activeTab = $(e.currentTarget).data("fc-tab");
			this._applyActiveTab();
		});
	}

	_applyActiveTab() {
		const id = this._activeTab || "shifts";
		this.body.find("a.fc-tab-link").removeClass("active");
		this.body.find(`[data-fc-tab="${id}"]`).addClass("active");
		this.body.find("[data-fc-panel]").hide();
		this.body.find(`[data-fc-panel="${id}"]`).show();
	}

	alerts(alerts) {
		if (!alerts.length) return "";
		const cls = { red: "danger", orange: "warning", blue: "info" };
		return alerts
			.map(
				(a) =>
					`<div class="alert alert-${
						cls[a.level] || "info"
					}" style="margin-bottom:var(--margin-sm)">${this.links.html(
						a.text,
						a.link
					)}</div>`
			)
			.join("");
	}

	shifts(shifts) {
		const ui = this.ui;
		const cards = shifts.map((s) => {
			if (!s.shift) {
				return `<div class="col-md-6"><div class="frappe-card" style="margin-bottom:var(--margin-md)">
					<div class="text-muted small">${ui.esc(s.station_name)}</div>
					<p>${ui.esc(__("No shift is open."))}</p>
					<button class="btn btn-primary btn-sm" data-new-shift="${ui.esc(s.station)}">${ui.esc(
					__("New Shift")
				)}</button>
				</div></div>`;
			}
			const sh = s.shift;
			const missing = sh.missing.length
				? `<ul class="small mb-2">${sh.missing
						.slice(0, 5)
						.map((m) => `<li>${ui.esc(m)}</li>`)
						.join("")}${
						sh.missing.length > 5
							? `<li class="text-muted">${ui.esc(
									__("{0} more", [sh.missing.length - 5])
							  )}</li>`
							: ""
				  }</ul>`
				: `<p class="small text-muted">${ui.esc(__("Nothing missing."))}</p>`;
			const errors = sh.errors
				.map(
					(e) =>
						`<div class="text-danger small">${ui.esc(
							String(e.message).includes(e.code)
								? e.message
								: `[${e.code}] ${e.message}`
						)}</div>`
				)
				.join("");
			return `<div class="col-md-6"><div class="frappe-card" style="margin-bottom:var(--margin-md)">
				<div class="d-flex justify-content-between"><span class="text-muted small">${ui.esc(
					s.station_name
				)}</span>${ui.pill(sh.status, "orange")}</div>
				<div>${this.links.html(sh.name, { route: ["Form", "Forecourt Shift", sh.name], options: {} })}
					<span class="text-muted small">${ui.esc(sh.shift_date)} · ${ui.esc(sh.template || "")}</span></div>
				<div class="progress" style="margin:var(--margin-sm) 0"><div class="progress-bar" style="width:${
					sh.progress.percent
				}%" role="progressbar" aria-valuenow="${
				sh.progress.percent
			}" aria-valuemin="0" aria-valuemax="100"></div></div>
				<div class="small" style="color:var(--text-color)">${ui.esc(
					__("{0} of {1} steps done", [sh.progress.done, sh.progress.total])
				)}</div>
				${missing}${errors}
			</div></div>`;
		});
		return ui.section(__("Current shift"), `<div class="row">${cards.join("")}</div>`);
	}

	company(c, data) {
		const ui = this.ui;
		const cur = c.currency;
		const kpi = (label, item) =>
			`<div class="col-sm-6 col-lg-3"><div class="frappe-card" style="margin-bottom:var(--margin-md)">
				<div class="text-muted small">${ui.esc(label)}</div>
				<h4 class="m-0">${this.links.html(ui.money(item.value, cur), item.link)}</h4></div></div>`;
		const ob = c.obligations;
		const obligation = (label, item) =>
			`<div class="col-sm-6"><div class="frappe-card" style="margin-bottom:var(--margin-md)">
				<div class="text-muted small">${ui.esc(label)}</div>
				<h4 class="m-0">${this.links.html(ui.money(item.value, cur), item.link)}</h4>
				<div class="small">${ui.esc(__("{0} open", [item.open_count]))} ·
				${
					item.overdue_count
						? this.links.html(
								__("{0} overdue", [item.overdue_count]),
								item.overdue_link,
								"text-danger"
						  )
						: ui.esc(__("0 overdue"))
				}</div>
			</div></div>`;
		const b = c.balances;
		const bal_rows = [
			[__("Cash"), b.cash, __("Available")],
			[__("Bank"), b.bank, __("Available")],
			[__("Card clearing"), b.card_clearing, __("Unsettled")],
			[__("Mobile money clearing"), b.mobile_clearing, __("Unsettled")],
		].flatMap(([group, accounts, kind]) =>
			accounts.map((a) => ({ group, account: a.account, balance: a.balance, kind }))
		);
		const bal = bal_rows.length
			? ui.table(
					[
						{ label: __("Type"), value: (r) => ui.esc(r.group) },
						{ label: __("Account"), value: (r) => ui.esc(r.account) },
						{
							label: __("Status"),
							value: (r) =>
								ui.pill(r.kind, r.kind === __("Available") ? "green" : "orange"),
						},
						{
							label: __("Balance"),
							align: "right",
							value: (r) => ui.money(r.balance, cur),
						},
					],
					bal_rows
			  )
			: ui.empty(__("No cash, bank or clearing accounts are set up."));
		const totals = `<div class="row" style="margin-bottom:var(--margin-md)">
			<div class="col-sm-6"><div class="frappe-card"><div class="text-muted small">${ui.esc(
				__("Available (cash and bank)")
			)}</div>
				<h4 class="m-0">${ui.money(b.available_total, cur)}</h4></div></div>
			<div class="col-sm-6"><div class="frappe-card"><div class="text-muted small">${ui.esc(
				__("Unsettled (card and mobile money)")
			)}</div>
				<h4 class="m-0">${ui.money(b.unsettled_total, cur)}</h4></div></div></div>`;
		const title = data.companies.length > 1 ? `${c.company}` : __("Business");
		const range =
			data.from_date === data.to_date
				? data.from_date
				: `${data.from_date} – ${data.to_date}`;
		return ui.section(
			`${title} · ${range}`,
			`<div class="row">${kpi(__("Sales"), c.kpis.sales)}${kpi(
				__("Expenses"),
				c.kpis.expenses
			)}</div>
			<div class="row">${obligation(__("Receivables"), ob.receivable)}${obligation(
				__("Payables"),
				ob.payable
			)}</div>
			<h6>${ui.esc(__("Balances"))} ${this.links.html(__("Cash position"), b.link)}</h6>${totals}${bal}`
		);
	}

	fuel_loss(loss) {
		const ui = this.ui;
		const body = loss.products.length
			? ui.table(
					[
						{ label: __("Product"), value: (r) => ui.esc(r.item_name) },
						{
							label: __("Shortage (L)"),
							align: "right",
							value: (r) => ui.qty(r.shortage_l),
						},
						{ label: __("Gain (L)"), align: "right", value: (r) => ui.qty(r.gain_l) },
					],
					loss.products
			  )
			: ui.empty(__("No closed shifts with tank variances this month."));
		return ui.section(
			__("Fuel loss this month"),
			body,
			this.links.html(__("Tank Reconciliation Report"), loss.link)
		);
	}
}

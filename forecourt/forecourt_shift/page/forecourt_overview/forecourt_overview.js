// Overview: the state of the current shift and the way to close it. The same page shows the
// business figures for one station or all stations (forecourt.api.overview.get_overview).

{
	const TABLE_VIEW = {
		meter_readings: "meters",
		tank_dips: "dips",
		cashiers: "cash-count",
		collections: "mobile-money",
		credit_sales: "credit-slips",
	};

	frappe.pages["forecourt-overview"].on_page_load = (wrapper) => {
		wrapper.screen = new ForecourtOverview(wrapper, __("Overview"), { allow_all: true });
	};
	frappe.pages["forecourt-overview"].on_page_show = (wrapper) => wrapper.screen.refresh();

	class ForecourtOverview extends forecourt.shift.Page {
		setup_fields() {
			const add = (fieldname, label, fieldtype, extra) =>
				this.page.add_field({
					fieldname,
					label,
					fieldtype,
					change: () => this.business && this.period_ready() && this.load(),
					...extra,
				});
			this.period = add("period", __("Period"), "Select", {
				options: ["Today", "This week", "This month", "Custom"],
				default: "Today",
			});
			this.from_date = add("from_date", __("From"), "Date");
			this.to_date = add("to_date", __("To"), "Date");

			// A large shift closes in a background job (F16).
			frappe.realtime.on("shift_closed", (r) => {
				if (r.shift !== this.doc?.name) return;
				this.load();
				if (r.error)
					frappe.msgprint({
						title: __("Close Failed"),
						message: __("Background close failed. See document comments for details."),
						indicator: "red",
					});
			});
		}

		period_ready() {
			const custom = this.period.get_value() === "Custom";
			this.from_date.$wrapper.toggle(custom);
			this.to_date.$wrapper.toggle(custom);
			return !custom || (this.from_date.get_value() && this.to_date.get_value());
		}

		load() {
			const all = this.scope.station === "All";
			this.business = all || this.show_business;
			this.period.$wrapper.toggle(!!this.business);
			this.shift_field.field.$wrapper.toggle(!this.business);
			if (this.business) return this.period_ready() && this.load_business(all);
			this.from_date.$wrapper.hide();
			this.to_date.$wrapper.hide();
			return super.load();
		}

		section(title, html) {
			return $(this.ui.section(title, html)).appendTo(this.body);
		}

		// ---- Current shift ----

		async render() {
			this.page.add_menu_item(__("Business Figures"), () => this.toggle_business(true));
			const { doc, data, ui } = this;
			if (!doc) return;
			this.add_actions();

			const missing = {
				meters: data.meters.rows.filter((r) =>
					["elec_cash", "elec_meter", "man_meter"].some((m) => r[m] && !r[m].closing)
				).length,
				dips: data.reconciliation.rows.filter((r) => r.actual_dip_l == null).length,
				"cash-count": data.cashiers.filter((c) => !c.count_submitted).length,
			};
			const $links = $('<div class="mb-4"></div>').appendTo(this.body);
			for (const [view, label] of [
				["meters", __("Meters")],
				["dips", __("Dips")],
				["mobile-money", __("Mobile Money")],
				["cards", __("Cards")],
				["credit-slips", __("Credit")],
				["item-sales", __("Items")],
				["expenses", __("Expenses")],
				["cash-count", __("Cash Count")],
			]) {
				const badge =
					data.shift.provisional && missing[view]
						? ` <span class="badge badge-danger">${missing[view]}</span>`
						: "";
				$(`<button class="btn btn-default btn-sm mr-2 mb-2">${label}${badge}</button>`)
					.on("click", () => ui.open_entry(view))
					.appendTo($links);
			}

			const $summary = $('<div class="report-summary mb-4"></div>').appendTo(this.body);
			for (const [label, value] of [
				[__("Fuel Sales"), data.summary.fuel],
				[__("Items"), data.summary.items],
				[__("Services"), data.summary.services],
				[__("Credit"), data.summary.credit],
				[__("Cash Difference"), doc.total_difference],
			]) {
				frappe.utils
					.build_summary_item({
						label,
						value,
						datatype: "Currency",
						currency: data.currency,
						indicator: label === __("Cash Difference") && value < 0 ? "Red" : "",
					})
					.appendTo($summary);
			}

			const money = (value) => ui.money(value, data.currency);
			const right = (label, value) => ({ label, align: "right", value });
			this.section(
				__("Sales by Product"),
				ui.table(
					[
						{ label: __("Product"), value: (r) => ui.esc(r.item) },
						right(__("Litres"), (r) => ui.qty(r.litres)),
						right(__("Price"), (r) => money(r.price)),
						right(__("Amount"), (r) => money(r.amount)),
					],
					data.products
				)
			);

			const basis = {
				elec_cash: __("E-cash"),
				elec_meter: __("E-vol"),
				man_meter: __("M-vol"),
			};
			const meters = Object.keys(basis).filter((m) => data.meters.show[m]);
			this.rows(
				this.section(
					__("Meters"),
					ui.table(
						[
							{ label: __("Nozzle"), value: (r) => ui.esc(r.nozzle) },
							{ label: __("Product"), value: (r) => ui.esc(this.meter(r).item) },
							{
								label: __("Cashier"),
								value: (r) => ui.esc(r.cashier_name || r.cashier),
							},
							...meters.flatMap((m) => [
								right(`${__("Opening")} ${basis[m]}`, (r) =>
									r[m] ? ui.qty(r[m].opening) : ""
								),
								right(`${__("Closing")} ${basis[m]}`, (r) =>
									r[m]?.closing ? ui.qty(r[m].closing) : "–"
								),
							]),
							right(__("Net Litres"), (r) => ui.qty(r.sales_qty_l)),
							right(__("Amount"), (r) => money(r.amount)),
							{
								label: __("Drift"),
								value: (r) =>
									r.drift_breach ? ui.pill(__("Drift"), "orange") : "",
							},
						],
						data.meters.rows
					)
				),
				() => ui.open_entry("meters")
			);

			this.rows(
				this.section(
					__("Cashiers"),
					ui.table(
						[
							{
								label: __("Cashier"),
								value: (r) => ui.esc(r.cashier_name || r.cashier),
							},
							right(__("Expected"), (r) => money(r.expected)),
							right(__("Accounted"), (r) => money(r.accounted)),
							right(__("Difference"), (r) => money(r.difference)),
							{ label: __("Status"), value: (r) => this.resolve_cell(r) },
						],
						data.cashiers
					)
				),
				(i) =>
					this.row_details(
						doc.cashiers[i],
						data.cashiers[i].cashier_name || data.cashiers[i].cashier
					)
			)
				.find("[data-resolve]")
				.on("click", (e) => {
					e.stopPropagation();
					this.resolve(data.cashiers[$(e.currentTarget).data("resolve")]);
				});

			this.rows(
				this.section(
					__("Tanks"),
					ui.table(
						[
							{ label: __("Tank"), value: (r) => ui.esc(r.tank_name) },
							right(__("Expected (L)"), (r) => ui.qty(r.expected_l)),
							right(__("Dip (L)"), (r) =>
								r.actual_dip_l == null ? "–" : ui.qty(r.actual_dip_l)
							),
							right(__("Variance (L)"), (r) =>
								r.variance_l == null ? "–" : ui.qty(r.variance_l)
							),
							right(__("Tolerance (L)"), (r) => ui.qty(r.tolerance_l)),
							{
								label: __("Status"),
								value: (r) =>
									ui.pill(
										__(r.status),
										{
											"Within tolerance": "green",
											Approved: "green",
											"Awaiting approval": "orange",
											"Needs reason": "red",
										}[r.status]
									),
							},
						],
						data.reconciliation.rows
					)
				),
				() => ui.open_entry("dips")
			);

			if (data.shift.provisional && doc.status !== "Abandoned") await this.readiness();
			if (this.doc === doc) this.reports();
		}

		meter(r) {
			return this.doc.meter_readings.find((m) => m.name === r.row);
		}

		rows($section, action) {
			$section
				.find("tbody tr")
				.attr("role", "button")
				.each((i, tr) => $(tr).on("click", () => action(i)));
			return $section;
		}

		resolve_cell(r) {
			if (r.resolved) return this.ui.pill(__("Resolved"), "green");
			if (!r.difference) return "";
			if (!this.data.shift.editable) return this.ui.pill(__("Not Resolved"), "red");
			return `<button class="btn btn-default btn-xs" data-resolve="${this.data.cashiers.indexOf(
				r
			)}">${__("Resolve")}</button>`;
		}

		add_actions() {
			const { page, doc, data } = this;
			const reload = () => this.load();
			if (data.shift.editable) {
				page.set_primary_action(__("Reconcile"), () =>
					forecourt.shift.reconcile(doc.name).then(reload)
				);
				// Matching feeds lists Payment Feed Entry, which not every shift role may read.
				if (frappe.model.can_read("Payment Feed Entry"))
					page.add_menu_item(__("Refresh Payment Feeds"), () =>
						forecourt.shift.refresh_feeds(doc.name).then(reload)
					);
			} else if (
				doc.status === "Reconciled" &&
				frappe.perm.has_perm(doc.doctype, 0, "submit")
			) {
				page.set_primary_action(__("Close Shift"), () =>
					forecourt.shift.close(doc, reload)
				);
			} else if (doc.status === "Pending Approval") {
				page.set_primary_action(__("Open Approval"), () =>
					forecourt.shift.open_form(doc.name, "resolutions")
				);
			}
			page.add_menu_item(__("Open Full Form"), () => forecourt.shift.open_form(doc.name));
			page.add_menu_item(__("Print Shift Report"), () =>
				frappe.set_route("print", doc.doctype, doc.name)
			);
			const draft = ["Open", "Counting", "Reconciled", "Pending Approval"].includes(
				doc.status
			);
			if (draft && forecourt.shift.can_abandon())
				page.add_menu_item(__("Abandon Draft"), () =>
					forecourt.shift.abandon(doc.name, reload)
				);
		}

		async readiness() {
			const { doc, ui } = this;
			const $section = this.section(__("Before You Can Close"), "");
			const r = await frappe.xcall(
				"forecourt.forecourt_shift.readiness.get_close_readiness",
				{
					shift_name: doc.name,
				}
			);
			$section.append(ui.pill(...forecourt.shift.readiness(r.state)));
			if (!r.items.length) return;
			$(
				ui.table(
					[
						{ label: __("Code"), value: (i) => ui.esc(i.code) },
						{ label: __("Area"), value: (i) => ui.esc(i.area) },
						{ label: __("Message"), value: (i) => ui.esc(i.message) },
						{ label: __("Fix"), value: (i) => ui.esc(i.fix) },
						{
							label: "",
							value: () =>
								`<button class="btn btn-default btn-xs">${__("Go To")}</button>`,
						},
					],
					r.items
				)
			)
				.addClass("mt-3")
				.appendTo($section)
				.find("button")
				.each((i, button) =>
					$(button).on("click", () => {
						const { table } = r.items[i];
						if (TABLE_VIEW[table]) ui.open_entry(TABLE_VIEW[table]);
						else forecourt.shift.open_form(doc.name, table);
					})
				);
		}

		reports() {
			const { station, name, company, shift_date } = this.doc;
			const period = { from_date: shift_date, to_date: shift_date };
			const links = new this.ui.Links();
			const html = [
				[
					"Daily Station Report",
					__("Daily Station Report"),
					{ company, station, ...period },
				],
				["Shift Reconciliation", __("Shift Reconciliation"), { forecourt_shift: name }],
				["Cashier Statement", __("Cashier Statement"), { company, station, ...period }],
				[
					"Wetstock Variance",
					__("Tank Reconciliation Report"),
					{ station, period: "Custom", ...period },
				],
			]
				.filter(([report]) => frappe.boot.user.all_reports[report])
				.map(([report, label, options]) =>
					links.html(label, { route: ["query-report", report], options }, "mr-4")
				);
			if (html.length) links.bind(this.section(__("Reports"), html.join(" ")));
		}

		resolve(row) {
			const field = (fieldname, extra) => {
				const df = frappe.meta.get_docfield("Shift Resolution", fieldname);
				return {
					fieldname,
					label: __(df.label),
					fieldtype: df.fieldtype,
					options: df.options,
					...extra,
				};
			};
			const dialog = new frappe.ui.Dialog({
				title: __("Resolve {0}", [row.cashier_name || row.cashier]),
				fields: [
					{
						fieldname: "difference",
						fieldtype: "Currency",
						label: __("Difference"),
						read_only: 1,
						default: row.difference,
					},
					field("action", {
						reqd: 1,
						options: ["Charge to cashier", "Write off", "Record excess"],
						default: row.difference < 0 ? "Charge to cashier" : "Record excess",
					}),
					field("amount", { options: "", reqd: 1, default: Math.abs(row.difference) }),
					field("reason", {
						reqd: 1,
						get_query: () => ({ filters: { applies_to_cashier: 1, disabled: 0 } }),
					}),
					field("note"),
				],
				primary_action_label: __("Save"),
				async primary_action({ action, amount, reason, note }) {
					dialog.disable_primary_action();
					try {
						await frappe.xcall("forecourt.api.sales_cash.add_resolution", {
							shift: screen.doc.name,
							values: {
								resolution_for: "Cashier",
								cashier: row.cashier,
								action,
								amount,
								reason,
								note,
							},
						});
						dialog.hide();
						screen.load();
					} finally {
						dialog.enable_primary_action();
					}
				},
			});
			const screen = this;
			dialog.show();
		}

		// ---- Business figures ----

		toggle_business(show) {
			this.show_business = show;
			this.load();
		}

		async load_business(all) {
			const request = (this.request = {});
			const data = await frappe.xcall("forecourt.api.overview.get_overview", {
				station: this.scope.station,
				period: this.period.get_value(),
				from_date: this.from_date.get_value(),
				to_date: this.to_date.get_value(),
			});
			if (request !== this.request) return;
			this.doc = null;
			this.page.clear_actions();
			this.page.clear_menu();
			this.page.clear_indicator();
			if (!all)
				this.page.set_primary_action(__("Current Shift"), () =>
					this.toggle_business(false)
				);
			this.links = new this.ui.Links();
			this.body.html(
				this.alerts(data.alerts) +
					this.stations(data.shifts) +
					data.companies.map((c) => this.company(c, data)).join("") +
					this.fuel_loss(data.fuel_loss)
			);
			this.links.bind(this.body);
		}

		alerts(alerts) {
			const level = { red: "danger", orange: "warning", blue: "info" };
			return alerts
				.map(
					(a) =>
						`<div class="alert alert-${level[a.level] || "info"}">${this.links.html(
							a.text,
							a.link
						)}</div>`
				)
				.join("");
		}

		stations(rows) {
			const { ui } = this;
			return ui.section(
				__("Stations"),
				ui.table(
					[
						{ label: __("Station"), value: (r) => ui.esc(r.station_name) },
						{
							label: __("Shift"),
							value: (r) =>
								r.shift
									? frappe.utils.get_form_link(
											"Forecourt Shift",
											r.shift.name,
											true
									  )
									: __("No shift is open."),
						},
						{
							label: __("Status"),
							value: (r) =>
								r.shift
									? ui.pill(...forecourt.shift.indicator(r.shift.status))
									: "",
						},
						{
							label: __("Steps Done"),
							value: (r) =>
								r.shift
									? `${r.shift.progress.done} / ${r.shift.progress.total}`
									: "",
						},
						{
							label: __("Blocking Items"),
							align: "right",
							value: (r) => (r.shift ? r.shift.error_count : ""),
						},
					],
					rows
				)
			);
		}

		company(c, data) {
			const { ui } = this;
			const { kpis, obligations, balances } = c;
			const amount = (item) => this.links.html(ui.money(item.value, c.currency), item.link);
			const open = (item) =>
				`${__("{0} open", [item.open_count])} · ${this.links.html(
					__("{0} overdue", [item.overdue_count]),
					item.overdue_link
				)}`;
			const right = (label, value) => ({ label, align: "right", value });
			const figures = ui.table(
				[
					{ label: __("Figure"), value: (r) => ui.esc(r[0]) },
					right(__("Amount"), (r) => r[1]),
					{ label: "", value: (r) => r[2] || "" },
				],
				[
					[__("Sales"), amount(kpis.sales)],
					[__("Expenses"), amount(kpis.expenses)],
					[
						__("Receivables"),
						amount(obligations.receivable),
						open(obligations.receivable),
					],
					[__("Payables"), amount(obligations.payable), open(obligations.payable)],
					[
						__("Available (cash and bank)"),
						ui.money(balances.available_total, c.currency),
					],
					[
						__("Unsettled (card and mobile money)"),
						ui.money(balances.unsettled_total, c.currency),
					],
				]
			);
			const accounts = [
				[__("Cash"), balances.cash],
				[__("Bank"), balances.bank],
				[__("Card clearing"), balances.card_clearing],
				[__("Mobile money clearing"), balances.mobile_clearing],
			].flatMap(([type, list]) => list.map((a) => ({ type, ...a })));
			const dates =
				data.from_date === data.to_date
					? frappe.datetime.str_to_user(data.from_date)
					: `${frappe.datetime.str_to_user(
							data.from_date
					  )} – ${frappe.datetime.str_to_user(data.to_date)}`;
			return ui.section(
				`${c.company} · ${dates}`,
				figures +
					ui.table(
						[
							{ label: __("Type"), value: (r) => ui.esc(r.type) },
							{ label: __("Account"), value: (r) => ui.esc(r.account) },
							right(__("Balance"), (r) => ui.money(r.balance, c.currency)),
						],
						accounts
					),
				this.links.html(__("Cash Position"), balances.link)
			);
		}

		fuel_loss(loss) {
			const { ui } = this;
			const right = (label, key) => ({
				label,
				align: "right",
				value: (r) => ui.qty(r[key]),
			});
			return ui.section(
				__("Fuel Loss This Month"),
				loss.products.length
					? ui.table(
							[
								{ label: __("Product"), value: (r) => ui.esc(r.item_name) },
								right(__("Shortage (L)"), "shortage_l"),
								right(__("Gain (L)"), "gain_l"),
							],
							loss.products
					  )
					: ui.empty(__("No closed shifts with tank variances this month.")),
				this.links.html(__("Tank Reconciliation Report"), loss.link)
			);
		}
	}
}

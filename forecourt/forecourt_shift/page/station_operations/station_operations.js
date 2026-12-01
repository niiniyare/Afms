frappe.pages["station-operations"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Operations"),
		single_column: true,
	});
	wrapper.station_operations = new ForecourtOperations(page);
};

frappe.pages["station-operations"].on_page_show = function (wrapper) {
	wrapper.station_operations && wrapper.station_operations.refresh();
};

class ForecourtOperations {
	constructor(page) {
		this.page = page;
		this.ui = forecourt.ui;
		this.shift = null;
		this.body = $(
			'<div class="station-operations" style="padding: 0 var(--padding-md)"></div>'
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
		if (this.scope && this.scope.info.stations.length) {
			this.page.set_primary_action(
				__("New Shift"),
				() => this.ui.newShiftDialog(this.scope.station, () => this.refresh()),
				"add"
			);
			this.page.add_inner_button(__("View Shifts"), () =>
				frappe.set_route("List", "Forecourt Shift", { station: this.scope.station })
			);
			this.page.add_inner_button(__("View Current Shift"), () => {
				const name = this.data && this.data.shift && this.data.shift.name;
				if (name) frappe.set_route("Form", "Forecourt Shift", name);
				else
					frappe.show_alert({
						message: __("There is no shift to show."),
						indicator: "orange",
					});
			});
		}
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
		const data = await frappe.xcall("forecourt.api.operations.get_operations", {
			station: this.scope.station,
			shift: this.shift,
		});
		this.data = data;
		this.shift = data.shift ? data.shift.name : null;
		this.shift_state.set(data.shifts, this.shift);
		this.render();
	}

	render() {
		const d = this.data;
		const ui = this.ui;
		this.links = new ui.Links();
		this.page.set_title(`${__("Operations")} · ${d.station.station_name}`);
		if (!d.shift) {
			this.body.html(
				ui.section(
					__("Shift"),
					`${ui.empty(
						__("There is no shift at this station yet.")
					)}<button class="btn btn-primary btn-sm" data-act="new-shift">${ui.esc(
						__("New Shift")
					)}</button>`
				) + this.incidents(d.incidents)
			);
			this.bind();
			return;
		}
		const s = d.shift;
		const context = `<div class="text-muted small" style="margin-bottom:var(--margin-md)">
			${ui.esc(d.station.station_name)} · ${this.links.html(s.name, {
			route: ["Form", "Forecourt Shift", s.name],
			options: {},
		})}
			· ${ui.esc(s.shift_start)} – ${ui.esc(s.shift_end)} · ${ui.pill(
			s.status,
			s.editable ? "orange" : "green"
		)}
			· ${ui.esc(__("Sales basis: {0}", [s.sales_basis || ""]))}
			${s.editable ? "" : ` · ${ui.esc(__("Read only"))}`}</div>`;
		this.body.html(
			context +
				this.meters(d.meters, s) +
				this.dips(d.dips, s) +
				this.reconciliation(d.reconciliation) +
				this.deliveries(d.deliveries) +
				this.own_use(d.own_use, s) +
				this.expenses(d.expenses, s) +
				this.incidents(d.incidents)
		);
		this.bind();
	}

	button(act, label, extra = "") {
		return `<button class="btn btn-default btn-xs" data-act="${act}" ${extra}>${this.ui.esc(
			label
		)}</button> `;
	}

	meters(m, s) {
		const ui = this.ui;
		const cell = (key) => (r) => {
			const c = r[key];
			if (!c) return "";
			return `${ui.qty(c.opening)} → ${c.closing ? ui.qty(c.closing) : "–"}${
				c.rollover ? " " + ui.pill(__("Rollover"), "orange") : ""
			}`;
		};
		const cols = [
			{ label: __("Island"), value: (r) => ui.esc(r.island || "") },
			{ label: __("Location"), value: (r) => ui.esc(r.location) },
		];
		if (m.show.elec_cash)
			cols.push({ label: __("Electronic Cash"), align: "right", value: cell("elec_cash") });
		if (m.show.elec_meter)
			cols.push({
				label: __("Electronic Litres"),
				align: "right",
				value: cell("elec_meter"),
			});
		if (m.show.man_meter)
			cols.push({ label: __("Manual Litres"), align: "right", value: cell("man_meter") });
		cols.push(
			{ label: __("RTT Litres"), align: "right", value: (r) => ui.qty(r.rtt_l) },
			{ label: __("Sales Qty"), align: "right", value: (r) => ui.qty(r.sales_qty_l) },
			{
				label: __("Sales Amount"),
				align: "right",
				value: (r) => ui.money(r.amount, this.currency()),
			},
			{ label: __("Cashier"), value: (r) => ui.esc(r.cashier_name || "") },
			{ label: __("Tank Name"), value: (r) => ui.esc(r.tank_name || "") },
			{
				label: "",
				value: (r) =>
					s.editable
						? `<a href="#" data-act="edit-meter" data-row="${ui.esc(r.row)}">${ui.esc(
								__("Enter")
						  )}</a>`
						: "",
			}
		);
		const lead = cols.length - 6;
		const totals = Array(lead).fill("");
		totals[0] = ui.esc(__("Total"));
		totals.push(
			ui.qty(m.totals.test_volume_l),
			ui.qty(m.totals.net_volume_l),
			ui.money(m.totals.amount, this.currency()),
			"",
			"",
			""
		);
		const actions =
			this.button("opening-source", __("Fetch Opening Readings")) +
			(s.editable ? this.button("add-reading", __("Add Reading")) : "");
		return ui.section(
			__("Meter Readings"),
			m.rows.length
				? ui.table(cols, m.rows, totals)
				: ui.empty(__("No meter readings on this shift.")),
			actions
		);
	}

	dips(dips, s) {
		const ui = this.ui;
		const anyChart = dips.rows.some((r) => r.by_chart);
		const cols = [
			{ label: __("Tank"), value: (r) => ui.esc(r.tank_name) },
			{ label: __("Product"), value: (r) => ui.esc(r.item) },
		];
		if (anyChart) {
			cols.push(
				{
					label: __("Dip (mm)"),
					align: "right",
					value: (r) => (r.by_chart ? ui.qty(r.dip_mm, 1) : ""),
				},
				{
					label: __("Water (mm)"),
					align: "right",
					value: (r) => (r.by_chart ? ui.qty(r.water_mm, 1) : ""),
				}
			);
		}
		cols.push(
			{ label: __("Dip (L)"), align: "right", value: (r) => ui.qty(r.dip_l) },
			{ label: __("Water (L)"), align: "right", value: (r) => ui.qty(r.water_l) },
			{
				label: __("Temperature"),
				align: "right",
				value: (r) => ui.esc(r.temperature_c || ""),
			},
			{ label: __("Reason"), value: (r) => ui.esc(r.reason || "") },
			{
				label: "",
				value: (r) =>
					s.editable
						? `<a href="#" data-act="edit-dip" data-row="${ui.esc(r.row)}">${ui.esc(
								__("Enter")
						  )}</a>`
						: "",
			}
		);
		let body = dips.rows.length
			? ui.table(cols, dips.rows)
			: ui.empty(__("No tanks on this shift."));
		if (dips.spot.length) {
			body +=
				`<h6>${ui.esc(__("Spot dips during the shift"))}</h6>` +
				ui.table(
					[
						{
							label: __("Dip"),
							value: (r) =>
								this.links.html(r.name, {
									route: ["Form", "Tank Dip", r.name],
									options: {},
								}),
						},
						{ label: __("Tank"), value: (r) => ui.esc(r.tank) },
						{ label: __("Time"), value: (r) => ui.esc(r.dipped_at) },
						{ label: __("Litres"), align: "right", value: (r) => ui.qty(r.volume_l) },
						{ label: __("Purpose"), value: (r) => ui.esc(r.purpose || "") },
					],
					dips.spot
				);
		}
		return ui.section(
			__("Dip Entries"),
			body,
			this.button("new-spot-dip", __("New Spot Dip"))
		);
	}

	reconciliation(rec) {
		const ui = this.ui;
		const colour = {
			"Within tolerance": "green",
			Approved: "green",
			"Awaiting dip": "gray",
			"Awaiting approval": "orange",
			"Needs reason": "red",
		};
		const cols = [
			{ label: __("Tank"), value: (r) => ui.esc(r.tank) },
			{ label: __("Opening (L)"), align: "right", value: (r) => ui.qty(r.opening_l) },
			{ label: __("Received (L)"), align: "right", value: (r) => ui.qty(r.received_l) },
			{
				label: __("Meter Sales (L)"),
				align: "right",
				value: (r) => ui.qty(r.meter_sales_l),
			},
			{ label: __("Own Use (L)"), align: "right", value: (r) => ui.qty(r.own_use_l) },
			{ label: __("Expected (L)"), align: "right", value: (r) => ui.qty(r.expected_l) },
			{
				label: __("Actual (L)"),
				align: "right",
				value: (r) => (r.actual_dip_l == null ? "–" : ui.qty(r.actual_dip_l)),
			},
			{
				label: __("Variance (L)"),
				align: "right",
				value: (r) => (r.variance_l == null ? "–" : ui.qty(r.variance_l)),
			},
			{ label: __("Tolerance (L)"), align: "right", value: (r) => ui.qty(r.tolerance_l) },
			{ label: __("Status"), value: (r) => ui.pill(__(r.status), colour[r.status]) },
			{ label: "", value: (r) => this.links.html(__("Report"), r.link) },
		];
		return ui.section(
			__("Tank Reconciliation"),
			(rec.rows.length
				? ui.table(cols, rec.rows)
				: ui.empty(__("No tanks on this shift."))) +
				`<p class="text-muted small mb-0">${ui.esc(
					__(
						"Shown for review. Nothing is adjusted here; a variance outside tolerance needs a reason and approval on the shift."
					)
				)}</p>`
		);
	}

	deliveries(rows) {
		const ui = this.ui;
		const body = rows.length
			? ui.table(
					[
						{
							label: __("GRN"),
							value: (r) =>
								this.links.html(r.name, {
									route: ["Form", "Purchase Receipt", r.name],
									options: {},
								}),
						},
						{ label: __("Supplier"), value: (r) => ui.esc(r.supplier) },
						{ label: __("Received"), value: (r) => ui.esc(r.posted_at) },
						{
							label: __("Delivery dips"),
							value: (r) =>
								r.dips
									.map((x) =>
										ui.esc(
											`${x.tank}: ${ui.qty(x.received_l)} L (${__(
												"invoiced"
											)} ${ui.qty(x.invoiced_l)}, ${__("variance")} ${ui.qty(
												x.variance_l
											)})`
										)
									)
									.join("<br>"),
						},
						{
							label: __("Status"),
							value: (r) =>
								ui.pill(
									r.docstatus ? __("Submitted") : __("Draft"),
									r.docstatus ? "green" : "orange"
								),
						},
					],
					rows
			  )
			: ui.empty(__("No fuel deliveries during this shift."));
		return ui.section(__("Deliveries"), body, this.button("new-grn", __("New GRN")));
	}

	own_use(rows, s) {
		const ui = this.ui;
		const body = rows.length
			? ui.table(
					[
						{
							label: __("Entry"),
							value: (r) =>
								this.links.html(r.name, {
									route: ["Form", "Stock Entry", r.name],
									options: {},
								}),
						},
						{ label: __("Purpose"), value: (r) => ui.esc(r.fms_use_purpose || "") },
						{ label: __("Nozzle"), value: (r) => ui.esc(r.fms_nozzle || "") },
						{ label: __("Litres"), align: "right", value: (r) => ui.qty(r.litres) },
						{
							label: __("Status"),
							value: (r) =>
								ui.pill(
									r.docstatus ? __("Submitted") : __("Draft"),
									r.docstatus ? "green" : "orange"
								),
						},
					],
					rows
			  )
			: ui.empty(__("No own use recorded on this shift."));
		return ui.section(__("Own Use"), body, this.button("new-own-use", __("New Own Use")));
	}

	expenses(e, s) {
		const ui = this.ui;
		const body = e.rows.length
			? ui.table(
					[
						{ label: __("Cashier"), value: (r) => ui.esc(r.cashier_name || "") },
						{ label: __("Expense type"), value: (r) => ui.esc(r.expense_type || "") },
						{ label: __("Reference"), value: (r) => ui.esc(r.reference || "") },
						{
							label: __("Amount"),
							align: "right",
							value: (r) => ui.money(r.amount, this.currency()),
						},
						{
							label: __("Attachment"),
							value: (r) =>
								r.has_attachment
									? ui.pill(__("Yes"), "green")
									: ui.pill(__("No"), "gray"),
						},
					],
					e.rows,
					["", "", ui.esc(__("Total")), ui.money(e.total, this.currency()), ""]
			  )
			: ui.empty(__("No expenses on this shift."));
		return ui.section(
			__("Expenses"),
			body,
			this.links.html(__("Station Expense Register"), e.link) +
				(s.editable ? " " + this.button("open-shift", __("Add on shift")) : "")
		);
	}

	incidents(rows) {
		const ui = this.ui;
		const body = rows.length
			? ui.table(
					[
						{
							label: __("Incident"),
							value: (r) =>
								this.links.html(r.name, {
									route: ["Form", "Forecourt Incident", r.name],
									options: {},
								}),
						},
						{ label: __("Time"), value: (r) => ui.esc(r.incident_time) },
						{ label: __("Category"), value: (r) => ui.esc(r.category || "") },
						{ label: __("Severity"), value: (r) => ui.esc(r.severity || "") },
						{
							label: __("Status"),
							value: (r) =>
								ui.pill(r.status, r.status === "Resolved" ? "green" : "orange"),
						},
						{ label: __("Description"), value: (r) => ui.esc(r.description || "") },
					],
					rows
			  )
			: ui.empty(__("No incidents recorded."));
		return ui.section(__("Incidents"), body, this.button("new-incident", __("New Incident")));
	}

	currency() {
		return frappe.boot.sysdefaults.currency;
	}

	bind() {
		this.links.bind(this.body);
		const d = this.data;
		this.body.off("click.act").on("click.act", "[data-act]", (e) => {
			e.preventDefault();
			const el = $(e.currentTarget);
			const act = el.data("act");
			const row = el.data("row");
			if (act === "new-shift") this.ui.newShiftDialog(d.station.name, () => this.refresh());
			if (act === "edit-meter") this.meter_dialog(row);
			if (act === "add-reading") this.add_reading();
			if (act === "opening-source") this.opening_source();
			if (act === "edit-dip") this.dip_dialog(row);
			if (act === "new-spot-dip") frappe.new_doc("Tank Dip", { station: d.station.name });
			if (act === "new-grn")
				frappe.new_doc("Purchase Receipt", {
					station: d.station.name,
					fms_forecourt_shift: this.shift,
				});
			if (act === "new-own-use")
				frappe.new_doc("Stock Entry", {
					stock_entry_type: "Fuel Own Use",
					station: d.station.name,
					fms_forecourt_shift: this.shift,
				});
			if (act === "new-incident")
				frappe.new_doc("Forecourt Incident", {
					station: d.station.name,
					shift: this.shift,
				});
			if (act === "open-shift") frappe.set_route("Form", "Forecourt Shift", this.shift);
		});
	}

	add_reading() {
		const rows = this.data.meters.rows;
		const dialog = new frappe.ui.Dialog({
			title: __("Add Reading"),
			fields: [
				{
					fieldname: "row",
					fieldtype: "Select",
					label: __("Nozzle"),
					reqd: 1,
					options: rows.map((r) => ({
						value: r.row,
						label: `${r.location} · ${r.tank_name || ""}`,
					})),
				},
			],
			primary_action_label: __("Next"),
			primary_action: (values) => {
				dialog.hide();
				this.meter_dialog(values.row);
			},
		});
		dialog.show();
	}

	meter_dialog(rowName) {
		const row = this.data.meters.rows.find((r) => r.row === rowName);
		if (!row) return;
		const fields = [
			{
				fieldname: "info",
				fieldtype: "HTML",
				options: `<p class="text-muted">${this.ui.esc(row.location)} · ${this.ui.esc(
					row.tank_name || ""
				)}</p>`,
			},
		];
		const values = {};
		[
			["elec_cash", __("Electronic Cash")],
			["elec_meter", __("Electronic Litres")],
			["man_meter", __("Manual Litres")],
		].forEach(([key, label]) => {
			const c = row[key];
			if (!c) return;
			fields.push(
				{
					fieldname: `opening_${key}`,
					fieldtype: "Float",
					label: `${label} ${__("opening")}`,
					default: c.opening,
					read_only: 1,
					precision: 3,
				},
				{
					fieldname: `closing_${key}`,
					fieldtype: "Float",
					label: `${label} ${__("closing")}`,
					default: c.closing || null,
					precision: 3,
				},
				{
					fieldname: `rollover_${key}`,
					fieldtype: "Check",
					label: __("Meter rolled over"),
					default: c.rollover,
				}
			);
		});
		fields.push(
			{
				fieldname: "test_volume_l",
				fieldtype: "Float",
				label: __("RTT Litres"),
				default: row.rtt_l,
				precision: 3,
			},
			{
				fieldname: "cashier",
				fieldtype: "Link",
				options: "Employee",
				label: __("Cashier"),
				default: row.cashier,
			}
		);
		const dialog = new frappe.ui.Dialog({
			title: __("Meter Reading"),
			fields,
			primary_action_label: __("Save"),
			primary_action: async (v) => {
				const out = {};
				[
					"closing_elec_cash",
					"closing_elec_meter",
					"closing_man_meter",
					"rollover_elec_cash",
					"rollover_elec_meter",
					"rollover_man_meter",
					"test_volume_l",
					"cashier",
				].forEach((k) => {
					if (k in v) out[k] = v[k];
				});
				dialog.disable_primary_action();
				try {
					await frappe.xcall("forecourt.api.operations.save_meter_reading", {
						shift: this.shift,
						row: rowName,
						values: out,
					});
					dialog.hide();
					frappe.show_alert({ message: __("Reading saved"), indicator: "green" });
					this.refresh();
				} catch (err) {
					dialog.enable_primary_action();
				}
			},
		});
		dialog.show();
	}

	dip_dialog(rowName) {
		const row = this.data.dips.rows.find((r) => r.row === rowName);
		if (!row) return;
		const fields = [
			{
				fieldname: "info",
				fieldtype: "HTML",
				options: `<p class="text-muted">${this.ui.esc(row.tank_name)} · ${this.ui.esc(
					row.mode || ""
				)}</p>`,
			},
		];
		if (row.by_chart) {
			fields.push(
				{
					fieldname: "dip_mm",
					fieldtype: "Float",
					label: __("Dip (mm)"),
					default: row.dip_mm,
					precision: 1,
				},
				{
					fieldname: "water_mm",
					fieldtype: "Float",
					label: __("Water (mm)"),
					default: row.water_mm,
					precision: 1,
				}
			);
		} else {
			fields.push(
				{
					fieldname: "dip_l",
					fieldtype: "Float",
					label: __("Dip (L)"),
					default: row.dip_l,
					precision: 3,
				},
				{
					fieldname: "water_l",
					fieldtype: "Float",
					label: __("Water (L)"),
					default: row.water_l,
					precision: 3,
				}
			);
		}
		fields.push(
			{
				fieldname: "temperature_c",
				fieldtype: "Float",
				label: __("Temperature"),
				default: row.temperature_c,
			},
			{
				fieldname: "reason",
				fieldtype: "Link",
				options: "Variance Reason",
				label: __("Reason"),
				default: row.reason,
			}
		);
		const dialog = new frappe.ui.Dialog({
			title: __("Dip Entry"),
			fields,
			primary_action_label: __("Save"),
			primary_action: async (v) => {
				const out = {};
				["dip_mm", "water_mm", "dip_l", "water_l", "temperature_c", "reason"].forEach(
					(k) => {
						if (k in v) out[k] = v[k];
					}
				);
				dialog.disable_primary_action();
				try {
					await frappe.xcall("forecourt.api.operations.save_shift_dip", {
						shift: this.shift,
						row: rowName,
						values: out,
					});
					dialog.hide();
					frappe.show_alert({ message: __("Dip saved"), indicator: "green" });
					this.refresh();
				} catch (err) {
					dialog.enable_primary_action();
				}
			},
		});
		dialog.show();
	}

	async opening_source() {
		const r = await frappe.xcall("forecourt.api.operations.get_opening_source", {
			shift: this.shift,
		});
		const bad = r.rows.filter((x) => !x.matches);
		const lines = [
			`<p>${this.ui.esc(__("Openings come from: {0}.", [r.source]))}</p>`,
			r.all_match
				? `<p class="text-success">${this.ui.esc(
						__("Every opening matches its source.")
				  )}</p>`
				: `<p class="text-danger">${this.ui.esc(
						__("These nozzles differ from the source:")
				  )}</p><ul>${bad
						.map(
							(x) =>
								`<li>${this.ui.esc(x.nozzle)}: ${this.ui.esc(
									x.differences.join(", ")
								)}</li>`
						)
						.join("")}</ul>`,
			`<p class="text-muted small">${this.ui.esc(
				__("Openings are fixed when the shift is created and cannot be changed here.")
			)}</p>`,
		];
		frappe.msgprint({ title: __("Opening Readings"), message: lines.join("") });
	}
}

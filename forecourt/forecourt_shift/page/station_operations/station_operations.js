frappe.pages["station-operations"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Shift Workspace"),
		single_column: true,
	});
	wrapper.station_operations = new ForecourtShiftWorkspace(page);
};

frappe.pages["station-operations"].on_page_show = function (wrapper) {
	wrapper.station_operations && wrapper.station_operations.refresh();
};

class ForecourtShiftWorkspace {
	constructor(page) {
		this.page = page;
		this.ui = forecourt.ui;
		this.shift = null;
		this._activeTab = this._readTabHash() || sessionStorage.getItem("fms_ws_tab") || "status";
		this._meterDirty = false;
		this._changedRows = new Set();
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
			this.page.add_inner_button(__("View Shift Form"), () => {
				const name = this.data && this.data.shift && this.data.shift.name;
				if (name) frappe.set_route("Form", "Forecourt Shift", name);
				else frappe.show_alert({ message: __("No shift to show."), indicator: "orange" });
			});
		}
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
		let data;
		try {
			data = await frappe.xcall("forecourt.api.shift_workspace.get_shift_workspace", {
				station: this.scope.station,
				shift: this.shift,
			});
		} catch (e) {
			return;
		}
		this.data = data;
		this.shift = data.shift ? data.shift.name : null;
		this.shift_state.set(data.shifts, this.shift);
		this.render();
	}

	render() {
		const d = this.data;
		const ui = this.ui;
		this.links = new ui.Links();
		this.page.set_title(`${__("Shift Workspace")} · ${d.station.station_name}`);

		if (!d.shift) {
			this.body.html(
				ui.section(
					__("Shift"),
					`${ui.empty(
						__("There is no shift at this station yet.")
					)}<button class="btn btn-primary btn-sm" data-act="new-shift">${ui.esc(
						__("New Shift")
					)}</button>`
				) + this._incidents_section(d.incidents || [])
			);
			this.links.bind(this.body);
			this._bind_no_shift();
			return;
		}

		const s = d.shift;
		const colour = { Draft: "orange", Posted: "green", Cancelled: "red" }[s.state] || "grey";
		const context = `<div class="text-muted small" style="margin-bottom:var(--margin-md)">
			${ui.esc(d.station.station_name)} · ${this.links.html(s.name, d.links.form)}
			· ${ui.esc(s.shift_date)} · ${ui.pill(s.state_label, colour)}
			${ui.pill(s.status, "grey")}
			${s.editable ? "" : ` · ${ui.esc(__("Read only"))}`}</div>`;

		const tabs = [
			{ id: "status", label: __("Status") },
			{ id: "meters", label: __("Meters") },
			{ id: "dips", label: __("Dips") },
			{ id: "collections", label: __("Collections") },
			{ id: "credit", label: __("Credit") },
			{ id: "cashiers", label: __("Cashiers") },
			{ id: "close", label: __("Close") },
		];
		const nav = ui.tabNav(tabs, this._activeTab);

		const metersActions = s.editable
			? `<div class="fc-tab-actions" style="border-top:1px solid var(--border-color);padding:var(--padding-sm) 0;margin-top:var(--margin-md)">
				${this.button("save-meters", __("Save Changes"), 'class="btn btn-primary btn-sm"')}
				${this.button("opening-source", __("Check Opening Readings"))}
				${this.button("add-reading", __("Add Reading"))}
			</div>`
			: "";

		const dipsActions = `<div class="fc-tab-actions" style="padding:var(--padding-sm) 0;border-top:1px solid var(--border-color);margin-top:var(--margin-md)">
			${s.editable ? this.button("new-spot-dip", __("New Spot Dip")) : ""}
			${this.button("view-reconciliation", __("View Reconciliation"))}
		</div>`;

		const collectionsActions = s.editable
			? `<div class="fc-tab-actions" style="padding:var(--padding-sm) 0;border-top:1px solid var(--border-color);margin-top:var(--margin-md)">
				${this.button("service-invoice", __("New Service Invoice"), 'class="btn btn-primary btn-xs"')}
				${this.button("add-mobile", __("Add Mobile Money"))}
				${this.button("add-card", __("Add Card"))}
				${this.button("add-collection", __("Add Other Collection"))}
				${this.button("add-expense", __("Add Expense"))}
				${this.button("add-drop", __("Add Drop to Safe"))}
				${this.links.html(__("Expense Register"), d.links.expense_report)}
			</div>`
			: "";

		const panels = `<div class="fc-tab-panels">
			<div data-fc-panel="status">
				${this.state_banner(s)}
				${this._summary_section(d)}
				${this._progress_section(s)}
				${this._incidents_section(d.incidents || [])}
			</div>
			<div data-fc-panel="meters" style="display:none">
				${this._meters_tab(d.meters, s)}
				${metersActions}
			</div>
			<div data-fc-panel="dips" style="display:none">
				${this._dips_tab(d.dips, s)}
				${dipsActions}
			</div>
			<div data-fc-panel="collections" style="display:none">
				${this._service_invoices_section(d)}
				${this._typed_collections(d, "Mobile Money")}
				${this._typed_collections(d, "Card")}
				${this._typed_collections(d, "Voucher")}
				${this._receipts_floats_section(d)}
				${this._payments_section(d)}
				${collectionsActions}
			</div>
			<div data-fc-panel="credit" style="display:none">
				${this._credit_tab(d)}
			</div>
			<div data-fc-panel="cashiers" style="display:none">
				${this._cashiers_section(d)}
			</div>
			<div data-fc-panel="close" style="display:none">
				${this._close_tab(d)}
			</div>
		</div>`;

		this.body.html(context + nav + panels);
		this._applyActiveTab();
		this._meterDirty = false;
		this._changedRows.clear();
		this.links.bind(this.body);
		this._bind_actions(d);
	}

	// ── Tab helpers ──────────────────────────────────────────────────────────────

	_applyActiveTab() {
		let id = this._activeTab || "status";
		if (!this.body.find(`[data-fc-panel="${id}"]`).length) {
			id = "status";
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
		sessionStorage.setItem("fms_ws_tab", id);
		window.location.hash = id;
		this._applyActiveTab();
	}

	button(act, label, extra = "") {
		return `<button class="btn btn-default btn-xs" data-act="${act}" ${extra}>${this.ui.esc(
			label
		)}</button> `;
	}

	money(value) {
		return this.ui.money(value, this.data.currency);
	}

	// ── Status tab ───────────────────────────────────────────────────────────────

	state_banner(s) {
		const ui = this.ui;
		if (s.state === "Posted") return "";
		if (s.state === "Cancelled")
			return `<div class="alert alert-danger">${ui.esc(
				__("This shift is cancelled. Nothing here was posted.")
			)}</div>`;
		const missing = s.missing_count
			? `<ul class="small mb-0">${s.missing
					.slice(0, 5)
					.map((m) => `<li>${ui.esc(m)}</li>`)
					.join("")}${
					s.missing_count > 5
						? `<li>${ui.esc(__("{0} more", [s.missing_count - 5]))}</li>`
						: ""
			  }</ul>`
			: "";
		return `<div class="alert alert-warning" style="margin-bottom:var(--margin-md)">
			<b>${ui.esc(__("Draft shift: figures are provisional and are not posted."))}</b>
			${ui.esc(__("They are working numbers and change until the shift is reconciled and submitted."))}
			${s.incomplete ? `<div class="small">${ui.esc(__("Still to enter:"))}</div>${missing}` : ""}
		</div>`;
	}

	_summary_section(d) {
		const ui = this.ui;
		const sm = d.summary;
		if (!sm) return "";
		const title = sm.provisional ? __("Sales Summary (provisional)") : __("Sales Summary");
		const card = (label, value) =>
			`<div class="col-sm-6 col-lg"><div class="frappe-card" style="margin-bottom:var(--margin-md)">
				<div class="text-muted small">${ui.esc(label)}</div>
				<h4 class="m-0">${this.money(value)}</h4>
			</div></div>`;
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

	_progress_section(s) {
		const ui = this.ui;
		if (!s || s.state === "Posted") return "";
		const pct = s.progress_percent || 0;
		const done = s.progress_done || 0;
		const total = s.progress_total || 0;
		const missing = s.missing_count
			? `<ul class="small">${(s.missing || [])
					.map((m) => `<li>${ui.esc(m)}</li>`)
					.join("")}</ul>`
			: `<p class="small" style="color:var(--text-color)">${ui.esc(
					__("All items complete — ready to close.")
			  )}</p>`;
		return ui.section(
			__("Shift Progress"),
			`<div class="progress" style="margin:var(--margin-sm) 0">
				<div class="progress-bar" style="width:${pct}%" role="progressbar" aria-valuenow="${pct}" aria-valuemin="0" aria-valuemax="100"></div>
			</div>
			<div class="small" style="color:var(--text-color)">${ui.esc(
				__("{0} of {1} steps done", [done, total])
			)}</div>
			${missing}`
		);
	}

	_incidents_section(rows) {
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

	// ── Meters tab ───────────────────────────────────────────────────────────────

	_meters_tab(m, s) {
		const ui = this.ui;
		if (!m || !m.rows.length)
			return ui.section(
				__("Meter Readings"),
				ui.empty(__("No meter readings on this shift."))
			);

		if (!s.editable) return this._meters_readonly(m, s);

		// Entry table: closing readings only (openings belong in reports).
		// Column order: Island, Nozzle, [Cash Mtr close+rollover], [Elec Mtr close+rollover],
		//               [Man Mtr close+rollover], RTT, Cashier
		const headers = [`<th>${ui.esc(__("Island"))}</th>`, `<th>${ui.esc(__("Nozzle"))}</th>`];
		if (m.show.elec_cash) {
			headers.push(
				`<th>${ui.esc(__("Cash Mtr"))}</th>`,
				`<th style="white-space:nowrap">${ui.esc(__("Rollover"))}</th>`
			);
		}
		if (m.show.elec_meter) {
			headers.push(
				`<th>${ui.esc(__("Elec Mtr"))}</th>`,
				`<th style="white-space:nowrap">${ui.esc(__("Rollover"))}</th>`
			);
		}
		if (m.show.man_meter) {
			headers.push(
				`<th>${ui.esc(__("Man Mtr"))}</th>`,
				`<th style="white-space:nowrap">${ui.esc(__("Rollover"))}</th>`
			);
		}
		headers.push(`<th>${ui.esc(__("RTT L"))}</th>`, `<th>${ui.esc(__("Cashier"))}</th>`);

		const rows = m.rows.map((r) => {
			const cells = [
				`<td>${ui.esc(r.island || "")}</td>`,
				`<td style="white-space:nowrap">${ui.esc(r.location)}</td>`,
			];
			[
				["elec_cash", "closing_elec_cash", "rollover_elec_cash"],
				["elec_meter", "closing_elec_meter", "rollover_elec_meter"],
				["man_meter", "closing_man_meter", "rollover_man_meter"],
			].forEach(([key, closingField, rolloverField]) => {
				if (!m.show[key]) return;
				const c = r[key] || {};
				// Use != null to preserve initialized 0 values (c.closing = 0 is valid, not blank)
				const closingVal = c.closing != null ? c.closing : "";
				cells.push(
					`<td><input type="number" class="form-control fc-meter-input"
						data-row="${ui.esc(r.row)}" data-field="${closingField}"
						value="${closingVal}" step="0.001" style="min-width:180px"
						placeholder="${ui.esc(__("Closing reading"))}"></td>`,
					`<td style="text-align:center"><input type="checkbox"
						class="fc-meter-input fc-rollover"
						tabindex="-1"
						data-row="${ui.esc(r.row)}" data-field="${rolloverField}"
						${c.rollover ? "checked" : ""}></td>`
				);
			});
			const rttVal = r.rtt_l != null ? r.rtt_l : "";
			cells.push(
				`<td><input type="number" class="form-control fc-meter-input"
					data-row="${ui.esc(r.row)}" data-field="test_volume_l"
					value="${rttVal}" step="0.001" style="min-width:120px"
					placeholder="${ui.esc(__("RTT L"))}"></td>`,
				`<td style="white-space:nowrap">${ui.esc(r.cashier_name || "")}</td>`
			);
			return `<tr data-meter-row="${ui.esc(r.row)}">${cells.join("")}</tr>`;
		});

		return `<div class="frappe-card fc-section" style="margin-bottom:var(--margin-lg)">
			<h5 style="margin-bottom:var(--margin-md)">${ui.esc(__("Meter Readings"))}</h5>
			<div class="table-responsive">
			<table class="table table-bordered table-sm">
			<thead><tr>${headers.join("")}</tr></thead>
			<tbody>${rows.join("")}</tbody>
			</table></div></div>`;
	}

	_meters_readonly(m, s) {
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
			{ label: __("Sales Amount"), align: "right", value: (r) => this.money(r.amount) },
			{ label: __("Cashier"), value: (r) => ui.esc(r.cashier_name || "") },
			{ label: __("Tank"), value: (r) => ui.esc(r.tank_name || "") }
		);
		const lead = cols.length - 6;
		const totals = Array(lead).fill("");
		totals[0] = ui.esc(__("Total"));
		totals.push(
			ui.qty(m.totals.test_volume_l),
			ui.qty(m.totals.net_volume_l),
			this.money(m.totals.amount),
			"",
			""
		);
		return ui.section(__("Meter Readings"), ui.table(cols, m.rows, totals));
	}

	// ── Dips tab ─────────────────────────────────────────────────────────────────

	_dips_tab(dips, s) {
		return (
			this._dips_section(dips, s) +
			this._deliveries_section(this.data.deliveries || [], s) +
			this._own_use_section(this.data.own_use || [], s)
		);
	}

	_dips_section(dips, s) {
		const ui = this.ui;
		if (!dips) return "";
		// Show the reading in its native unit per tank — mm for chart-entry tanks,
		// litres for direct-entry tanks — never both columns together.
		const dipValue = (r) =>
			r.by_chart
				? r.dip_mm != null
					? ui.qty(r.dip_mm, 1) + " mm"
					: "–"
				: r.dip_l != null
				? ui.qty(r.dip_l) + " L"
				: "–";
		const waterValue = (r) =>
			r.by_chart
				? r.water_mm != null
					? ui.qty(r.water_mm, 1) + " mm"
					: "–"
				: r.water_l != null
				? ui.qty(r.water_l) + " L"
				: "–";
		const cols = [
			{ label: __("Tank"), value: (r) => ui.esc(r.tank_name) },
			{ label: __("Product"), value: (r) => ui.esc(r.item) },
			{ label: __("Opening (L)"), align: "right", value: (r) => ui.qty(r.opening_l) },
			{ label: __("Expected (L)"), align: "right", value: (r) => ui.qty(r.expected_l) },
			{ label: __("Dip"), align: "right", value: dipValue },
			{ label: __("Water"), align: "right", value: waterValue },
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
			},
		];
		let body = dips.rows.length
			? ui.table(cols, dips.rows)
			: ui.empty(__("No tanks on this shift."));
		if (dips.spot && dips.spot.length) {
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
		return ui.section(__("Dip Entries"), body);
	}

	_deliveries_section(rows, s) {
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
									.map((x) => {
										// Show before→after offloading if recorded; fall back to received/invoiced/variance
										let detail;
										if (x.volume_before_l || x.volume_after_l) {
											detail = `${__("before")} ${ui.qty(
												x.volume_before_l
											)} L → ${__("after")} ${ui.qty(x.volume_after_l)} L`;
											if (x.sales_during_drop_l)
												detail += ` (${__("sales during drop")} ${ui.qty(
													x.sales_during_drop_l
												)} L)`;
											detail += ` · ${__("received")} ${ui.qty(
												x.received_l
											)} L · ${__("variance")} ${ui.qty(x.variance_l)} L`;
										} else {
											detail = `${__("received")} ${ui.qty(
												x.received_l
											)} L (${__("invoiced")} ${ui.qty(x.invoiced_l)}, ${__(
												"variance"
											)} ${ui.qty(x.variance_l)})`;
										}
										return ui.esc(`${x.tank}: `) + detail;
									})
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
		const grnButton = s && s.editable ? this.button("new-grn", __("New GRN")) : "";
		return ui.section(__("Deliveries"), body, grnButton);
	}

	_own_use_section(rows, s) {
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
		const ownUseButton = s && s.editable ? this.button("new-own-use", __("New Own Use")) : "";
		return ui.section(__("Own Use"), body, ownUseButton);
	}

	// ── Collections tab ──────────────────────────────────────────────────────────

	_service_invoices_section(d) {
		const ui = this.ui;
		const si = d.service_invoices;
		if (!si) return "";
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
		return ui.section(__("Service Invoices"), body);
	}

	_typed_collections(d, type) {
		const ui = this.ui;
		const rows = (d.collections && d.collections.rows ? d.collections.rows : []).filter(
			(r) => r.type === type
		);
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

	_receipts_floats_section(d) {
		const ui = this.ui;
		const rf = d.receipts_floats;
		if (!rf) return "";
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
			`<h6>${ui.esc(__("Opening Floats"))}</h6>${floats}<h6>${ui.esc(
				__("Debt receipts")
			)}</h6>${receipts}`
		);
	}

	_payments_section(d) {
		const ui = this.ui;
		const p = d.payments;
		if (!p) return "";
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
			__("Expenses & Drops"),
			`<h6>${ui.esc(__("Expenses"))}</h6>${expenses}<h6>${ui.esc(
				__("Drops to safe")
			)}</h6>${drops}`
		);
	}

	// ── Credit tab ───────────────────────────────────────────────────────────────

	_credit_tab(d) {
		const ui = this.ui;
		const cs = d.credit_sales;
		if (!cs || !cs.rows.length)
			return ui.section(
				__("Credit Fuel Sales"),
				ui.empty(__("No credit fuel sales on this shift."))
			);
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

	// ── Cashiers tab ─────────────────────────────────────────────────────────────

	_cashiers_section(d) {
		const ui = this.ui;
		const rows = d.cashiers;
		if (!rows || !rows.length)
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

	// ── Close tab ────────────────────────────────────────────────────────────────

	_close_tab(d) {
		const ui = this.ui;
		const s = d.shift;
		if (!s) return "";

		if (s.state === "Posted") {
			return ui.section(
				__("Shift Closed"),
				`<div class="alert alert-success">${ui.esc(
					__("This shift has been closed and posted. All documents are in ERPNext.")
				)}</div>
				<p>${this.links.html(__("View Shift Form"), d.links.form)}</p>`
			);
		}

		if (s.state === "Cancelled") {
			return ui.section(
				__("Cancelled"),
				`<div class="alert alert-danger">${ui.esc(__("This shift is cancelled."))}</div>`
			);
		}

		if (s.status === "Closing") {
			return ui.section(
				__("Close Shift"),
				`<div class="alert alert-info">${ui.esc(
					__("Closing is in progress in the background. Refresh in a moment.")
				)}</div>`
			);
		}

		if (!s.editable) {
			return ui.section(
				__("Close Shift"),
				`<div class="alert alert-warning">${ui.esc(
					__("You do not have permission to close this shift.")
				)}</div>`
			);
		}

		if (s.missing_count > 0) {
			const list = (s.missing || []).map((m) => `<li>${ui.esc(m)}</li>`).join("");
			return ui.section(
				__("Close Shift"),
				`<div class="alert alert-warning">
					<b>${ui.esc(__("{0} items remaining before the shift can be closed:", [s.missing_count]))}</b>
					<ul class="small mb-0">${list}</ul>
				</div>
				<p class="text-muted small">${ui.esc(
					__("Complete all items above, then return here to close.")
				)}</p>`
			);
		}

		const pct = s.progress_percent || 100;
		return ui.section(
			__("Close Shift"),
			`<div class="alert alert-success">
				<b>${ui.esc(__("All items complete — ready to close."))}</b>
				${ui.esc(
					__(
						"Closing will post all meters, dips, collections and cashier figures as ERPNext documents."
					)
				)}
			</div>
			<div class="progress" style="margin:var(--margin-sm) 0;max-width:400px">
				<div class="progress-bar bg-success" style="width:${pct}%" role="progressbar"></div>
			</div>
			<p class="text-muted small">${ui.esc(
				__("{0} of {1} steps done", [s.progress_done || 0, s.progress_total || 0])
			)}</p>
			<button class="btn btn-primary" data-act="close-shift">${ui.esc(
				__("Close and Post Shift")
			)}</button>`
		);
	}

	// ── Event binding ─────────────────────────────────────────────────────────────

	_bind_no_shift() {
		this.body.off("click.ws-ns").on("click.ws-ns", "[data-act]", (e) => {
			e.preventDefault();
			const act = $(e.currentTarget).data("act");
			if (act === "new-shift")
				this.ui.newShiftDialog(this.data.station.name, () => this.refresh());
			if (act === "new-incident")
				frappe.new_doc("Forecourt Incident", { station: this.data.station.name });
		});
	}

	_bind_actions(d) {
		// Tab switching with unsaved-meter warning
		this.body.off("click.ws-tabs").on("click.ws-tabs", "a.fc-tab-link", (e) => {
			e.preventDefault();
			const id = $(e.currentTarget).data("fc-tab");
			if (id === this._activeTab) return;
			if (this._activeTab === "meters" && this._meterDirty) {
				frappe.confirm(__("Unsaved meter readings will be lost. Continue?"), () => {
					this._meterDirty = false;
					this._changedRows.clear();
					this._switchTab(id);
				});
			} else {
				this._switchTab(id);
			}
		});

		// Track meter input changes
		this.body
			.off("input.meter change.meter")
			.on("input.meter change.meter", ".fc-meter-input", (e) => {
				this._meterDirty = true;
				const row = $(e.target).closest("[data-meter-row]").data("meter-row");
				if (row) this._changedRows.add(String(row));
			});

		// Keyboard navigation for inline meter inputs
		this.body.off("keydown.meter").on("keydown.meter", ".fc-meter-input", (e) => {
			if (e.key !== "Tab") return;
			const inputs = this.body.find(".fc-meter-input").toArray();
			const idx = inputs.indexOf(e.target);
			const next = inputs[idx + (e.shiftKey ? -1 : 1)];
			if (next) {
				e.preventDefault();
				next.focus();
			}
		});

		this.body.off("click.ws").on("click.ws", "[data-act]", (e) => {
			e.preventDefault();
			const el = $(e.currentTarget);
			const act = el.data("act");
			const row = el.data("row");

			// Global
			if (act === "new-shift") this.ui.newShiftDialog(d.station.name, () => this.refresh());

			// Meters
			if (act === "save-meters") this._save_meters();
			if (act === "edit-meter") this.meter_dialog(row);
			if (act === "add-reading") this.add_reading();
			if (act === "opening-source") this.opening_source();

			// Dips
			if (act === "edit-dip") this.dip_dialog(row);
			if (act === "new-spot-dip") frappe.new_doc("Tank Dip", { station: d.station.name });
			if (act === "view-reconciliation") this._reconciliation_popup();

			// Deliveries / own use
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

			// Collections
			if (act === "service-invoice") this.service_dialog();
			if (act === "add-collection") this.collection_dialog(d);
			if (act === "add-card") this.collection_dialog(d, "Card");
			if (act === "add-mobile") this.collection_dialog(d, "Mobile Money");
			if (act === "add-expense") this.payment_dialog(d, "Expense");
			if (act === "add-drop") this.payment_dialog(d, "Drop");

			// Cashiers
			if (act === "enter-cash") this.cash_count_dialog(d, el.data("cashier"));
			if (act === "add-resolution")
				this.resolution_dialog(d, el.data("cashier"), el.data("diff"));

			// Incidents
			if (act === "new-incident")
				frappe.new_doc("Forecourt Incident", {
					station: d.station.name,
					shift: this.shift,
				});

			// Close
			if (act === "close-shift") this._do_close_shift();
		});
	}

	// ── Meters actions ────────────────────────────────────────────────────────────

	async _save_meters() {
		if (!this._changedRows.size) {
			frappe.show_alert({ message: __("No changes to save."), indicator: "blue" });
			return;
		}
		const $btn = this.body.find("[data-act='save-meters']");
		$btn.prop("disabled", true).text(__("Saving…"));
		const rows = Array.from(this._changedRows);
		try {
			for (const rowName of rows) {
				const values = {};
				this.body.find(`.fc-meter-input[data-row="${rowName}"]`).each((_, el) => {
					const $el = $(el);
					const field = $el.data("field");
					if ($el.is(":checkbox")) {
						values[field] = $el.is(":checked") ? 1 : 0;
					} else {
						const v = $el.val();
						values[field] = v === "" ? null : parseFloat(v);
					}
				});
				await frappe.xcall("forecourt.api.operations.save_meter_reading", {
					shift: this.shift,
					row: rowName,
					values,
				});
			}
			frappe.show_alert({ message: __("Readings saved"), indicator: "green" });
			this._meterDirty = false;
			this._changedRows.clear();
			this.refresh();
		} catch (err) {
			$btn.prop("disabled", false).text(__("Save Changes"));
		}
	}

	_reconciliation_popup() {
		const rec = this.data && this.data.reconciliation;
		if (!rec) return;
		const ui = this.ui;
		const d = this.data;
		const colour = {
			"Within tolerance": "green",
			Approved: "green",
			"Awaiting dip": "gray",
			"Awaiting approval": "orange",
			"Needs reason": "red",
		};
		const links = new ui.Links();
		const cols = [
			{ label: __("Tank"), value: (r) => ui.esc(r.tank_name || r.tank) },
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
			{ label: "", value: (r) => links.html(__("Report"), r.link) },
		];
		const body = rec.rows.length
			? ui.table(cols, rec.rows)
			: ui.empty(__("No tanks on this shift."));
		const title = `${d.station.station_name} · ${d.shift.name} — ${__("Tank Reconciliation")}`;
		const dialog = new frappe.ui.Dialog({
			title,
			fields: [{ fieldname: "content", fieldtype: "HTML" }],
		});
		dialog
			.get_field("content")
			.$wrapper.html(
				body +
					`<p class="text-muted small mb-0">${ui.esc(
						__(
							"Shown for review. Nothing is adjusted here; a variance outside tolerance needs a reason and approval on the shift."
						)
					)}</p>`
			);
		links.bind(dialog.$wrapper);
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

	// ── Close action ──────────────────────────────────────────────────────────────

	async _do_close_shift() {
		const d = this.data;
		const ui = this.ui;
		const sm = d.summary;
		const fmt_cur = (v) => ui.money(v || 0, d.currency);
		const rows = [
			[__("Station"), frappe.utils.escape_html(d.station.station_name || "")],
			[__("Shift Date"), frappe.format(d.shift.shift_date, { fieldtype: "Date" })],
			["—", ""],
			[__("Fuel"), fmt_cur(sm && sm.fuel)],
			[__("Services"), fmt_cur(sm && sm.services)],
			[__("Credit Sales"), fmt_cur(sm && sm.credit)],
			["—", ""],
			[__("Total"), fmt_cur(sm && sm.total)],
		];
		let table_html = `<table class="table table-condensed" style="font-size:0.9em;margin:0"><tbody>`;
		for (const [label, value] of rows) {
			if (label === "—") {
				table_html += `<tr><td colspan="2"><hr style="margin:4px 0"></td></tr>`;
			} else {
				table_html += `<tr><td style="color:#888;padding:2px 8px 2px 0;white-space:nowrap">${label}</td><td style="text-align:right;padding:2px 0">${value}</td></tr>`;
			}
		}
		table_html += `</tbody></table>`;

		const dialog = new frappe.ui.Dialog({
			title: __("Close Shift"),
			fields: [{ fieldname: "summary_html", fieldtype: "HTML", options: table_html }],
			primary_action_label: __("Close and Post"),
			secondary_action_label: __("Cancel"),
			primary_action: () => {
				dialog.disable_primary_action();
				frappe.call({
					method: "forecourt.forecourt_shift.close.close_shift",
					args: { shift_name: this.shift },
					callback: (r) => {
						if (r.exc) {
							dialog.enable_primary_action();
							return;
						}
						dialog.hide();
						if (r.message === "submitted") {
							frappe.show_alert({
								message: __("Shift closed and posted."),
								indicator: "green",
							});
						} else {
							frappe.show_alert({
								message: __("Closing shift in background…"),
								indicator: "blue",
							});
						}
						this.refresh();
					},
				});
			},
			secondary_action() {
				dialog.hide();
			},
		});
		dialog.show();
	}

	// ── Dialogs ───────────────────────────────────────────────────────────────────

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
		const rows = this.data.dips.rows;
		const currentIdx = rows.findIndex((r) => r.row === rowName);
		const nextRow = rows[currentIdx + 1] || null;
		const primaryLabel = nextRow ? __("Save & Next") : __("Save");
		const dialog = new frappe.ui.Dialog({
			title: __("Dip Entry — {0}", [row.tank_name]),
			fields,
			primary_action_label: primaryLabel,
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
					await this.refresh();
					if (nextRow && this.data && this.data.shift && this.data.shift.editable)
						this.dip_dialog(nextRow.row);
				} catch (err) {
					dialog.enable_primary_action();
				}
			},
		});
		dialog.show();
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
					await frappe.xcall("forecourt.api.sales_cash.add_collection", {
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
					await frappe.xcall("forecourt.api.sales_cash.save_cash_count", {
						shift: this.shift,
						cashier,
						cash_counted: values.cash_counted,
					});
					dialog.hide();
					frappe.show_alert({ message: __("Cash count saved"), indicator: "green" });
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
						message: __("Service invoice {0} created", [r.name]),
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

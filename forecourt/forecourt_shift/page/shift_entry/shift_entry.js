// One screen for every list of rows on the current shift, chosen by the route (/desk/shift-entry/<view>).
// Columns are Forecourt Shift child fields; labels and formats come from the DocType.
// Saving goes through the existing server methods, one row at a time.

{
	const OPERATIONS = "forecourt.api.operations";
	const SALES_CASH = "forecourt.api.sales_cash";
	const METERS = ["elec_cash", "elec_meter", "man_meter"];
	const CHART_MODE = "Depth via calibration chart";
	const MEANS = "collections";

	const VIEWS = {
		meters: {
			title: __("Meter Readings"),
			table: "meter_readings",
			method: "save_meter_reading",
			columns: (doc) => [
				"nozzle",
				"item",
				"cashier",
				"price",
				...METERS.filter((m) => doc.meter_readings.some((r) => r[`rec_${m}`])).flatMap(
					(m) => [`opening_${m}`, `closing_${m}`, `rollover_${m}`]
				),
				"test_volume_l",
				"own_use_l",
				"net_volume_l",
				"amount",
			],
			editable(fieldname, row) {
				const meter = METERS.find((m) => fieldname.endsWith(m));
				if (meter) return !fieldname.startsWith("opening_") && row[`rec_${meter}`];
				return ["cashier", "test_volume_l"].includes(fieldname);
			},
			warning(row) {
				const low = METERS.some(
					(m) =>
						row[`rec_${m}`] &&
						row[`closing_${m}`] &&
						!row[`rollover_${m}`] &&
						row[`closing_${m}`] < row[`opening_${m}`]
				);
				if (low) return __("Lower than opening. Check, or tick Rollover.");
				if (row.drift_breach && !row.drift_reason)
					return __("Meters differ by more than the tolerance.");
			},
			total: (d) =>
				`${frappe.format(
					d.meters.totals.net_volume_l,
					{ fieldtype: "Float" },
					{ inline: 1 }
				)} L`,
			amount: (d) => d.meters.totals.amount,
		},
		dips: {
			title: __("Closing Dips"),
			table: "tank_dips",
			method: "save_shift_dip",
			columns: (doc) => [
				"tank",
				"item",
				"opening_l",
				"receipts_l",
				"sales_l",
				"own_use_l",
				"transfers_l",
				"expected_l",
				...(doc.tank_dips.some((r) => r.dip_entry_mode === CHART_MODE)
					? ["dip_mm", "water_mm"]
					: []),
				"dip_l",
				"water_l",
				"variance_l",
				"variance_pct",
				"flag",
				"reason",
				"temperature_c",
			],
			editable(fieldname, row) {
				const chart = row.dip_entry_mode === CHART_MODE;
				if (["dip_mm", "water_mm"].includes(fieldname)) return chart;
				if (["dip_l", "water_l"].includes(fieldname)) return !chart;
				return ["reason", "temperature_c"].includes(fieldname);
			},
			warning: (row) =>
				flt(row.dip_l) && !row.within_tolerance && !row.reason
					? __("Outside tolerance. Give a reason.")
					: "",
		},
		"mobile-money": {
			title: __("Mobile Money"),
			table: MEANS,
			type: "Mobile Money",
			columns: () => [
				"transaction_time",
				"cashier",
				"provider",
				"till_or_terminal",
				"reference",
				"payer",
				"amount",
				"payment_entry",
			],
			fields: () => [
				provider("Mobile Money", { reqd: 1 }),
				{ fieldname: "reference", reqd: 1 },
			],
			amount: (d, doc) => doc.total_mobile,
		},
		cards: {
			title: __("Cards"),
			table: MEANS,
			type: "Card",
			columns: () => VIEWS["mobile-money"].columns(),
			fields: () => [
				provider("Card"),
				{ fieldname: "mode_of_payment" },
				{ fieldname: "reference", reqd: 1 },
			],
			amount: (d, doc) => doc.total_card,
		},
		vouchers: {
			title: __("Vouchers"),
			table: MEANS,
			type: "Voucher",
			columns: () => ["cashier", "mode_of_payment", "reference", "amount", "payment_entry"],
			fields: () => [{ fieldname: "mode_of_payment" }, { fieldname: "reference" }],
			amount: (d) => d.collections.totals.Voucher,
		},
		"credit-slips": {
			title: __("Credit Slips"),
			table: "credit_sales",
			columns: () => [
				"slip_no",
				"cashier",
				"customer",
				"vehicle",
				"item",
				"qty",
				"rate",
				"amount",
				"over_limit",
			],
			amount: (d) => d.credit_sales.total,
		},
		"item-sales": {
			title: __("Item Sales"),
			table: "item_sales",
			columns: () => ["cashier", "item", "qty", "rate", "amount"],
			amount: (d, doc) => doc.total_item_amount,
		},
		services: { title: __("Service Invoices"), amount: (d) => d.service_invoices.total },
		expenses: {
			title: __("Expenses"),
			table: MEANS,
			type: "Expense",
			columns: () => ["cashier", "expense_type", "reference", "amount", "attachment"],
			fields: () => [{ fieldname: "expense_type", reqd: 1 }, { fieldname: "reference" }],
			amount: (d) => d.payments.expenses_total,
		},
		"debt-receipts": {
			title: __("Debt Receipts"),
			table: MEANS,
			type: "Debt Receipt",
			columns: () => [
				"cashier",
				"customer",
				"paid_by",
				"provider",
				"reference",
				"amount",
				"payment_entry",
			],
			fields: () => {
				const not_cash = "eval:doc.paid_by && doc.paid_by != 'Cash'";
				const required = { depends_on: not_cash, mandatory_depends_on: not_cash };
				return [
					{ fieldname: "customer", reqd: 1 },
					{ fieldname: "paid_by", default: "Cash", reqd: 1 },
					{ fieldname: "provider", ...required },
					{ fieldname: "reference", ...required },
				];
			},
			amount: (d) => d.collections.totals["Debt Receipt"],
		},
		drops: {
			title: __("Cash Drops"),
			table: MEANS,
			type: "Drop",
			columns: () => ["cashier", "reference", "amount"],
			fields: () => [{ fieldname: "reference" }],
			amount: (d) => d.payments.drops_total,
		},
		"cash-count": {
			title: __("Cash Count"),
			table: "cashiers",
			columns: () => [
				"cashier",
				"float_amount",
				"cash_counted",
				"expected",
				"accounted",
				"difference",
				"resolved",
			],
			editable: (fieldname) => fieldname === "cash_counted",
			amount: (d, doc) => doc.total_cash,
		},
	};

	const provider = (type, extra) => ({
		fieldname: "provider",
		get_query: () => ({ filters: { provider_type: type, disabled: 0 } }),
		...extra,
	});

	frappe.pages["shift-entry"].on_page_load = (wrapper) => {
		wrapper.screen = new ShiftEntry(wrapper, __("Shift Entry"));
	};
	frappe.pages["shift-entry"].on_page_show = (wrapper) => wrapper.screen.open();

	class ShiftEntry extends forecourt.shift.Page {
		setup_fields() {
			this.cashier_filter = this.page.add_field({
				fieldname: "cashier",
				label: __("Cashier"),
				fieldtype: "Select",
				change: () => this.filter_rows(),
			});
			this.search = this.page.add_field({
				fieldname: "search",
				label: __("Search"),
				fieldtype: "Data",
				input: () => this.filter_rows(),
				change: () => this.filter_rows(),
			});
		}

		open() {
			// Sidebar links pass ?view=; Frappe keeps only one sidebar link per page and filter.
			const name =
				frappe.route_options?.view ||
				new URLSearchParams(window.location.search).get("view") ||
				frappe.get_route()[1];
			frappe.route_options = null;
			this.view = VIEWS[name] || VIEWS.meters;
			this.page.set_title(this.view.title);
			return this.refresh();
		}

		render() {
			const { view, doc, data, page } = this;
			if (!doc) return;
			this.cashier_filter.df.options = [{ value: "", label: "" }, ...this.cashier_options()];
			this.cashier_filter.refresh();
			this.cashier_filter.$wrapper.toggle(view !== VIEWS.dips && view !== VIEWS.services);

			page.add_menu_item(__("Overview"), () => frappe.set_route("forecourt-overview"));
			page.add_menu_item(__("Open Full Form"), () =>
				forecourt.shift.open_form(doc.name, view.table)
			);
			if (view.table === MEANS) {
				page.add_menu_item(__("Vouchers"), () => forecourt.ui.open_entry("vouchers"));
				if (data.shift.editable)
					page.add_menu_item(__("Import Statement"), () =>
						forecourt.shift.import_statement(doc.name, () => this.load())
					);
			}
			if (view === VIEWS.meters) {
				page.add_menu_item(__("Check Openings"), () => this.check_openings());
			}
			if (view === VIEWS["cash-count"]) {
				this.body.append(`<p>${__("Count all cash in hand, including the float.")}</p>`);
			}
			if (data.shift.editable) this.add_button();

			if (view === VIEWS.services) this.render_services();
			else this.render_rows();

			const count =
				view === VIEWS.services ? data.service_invoices.rows.length : this.rows.length;
			this.footer = $('<p class="text-muted"></p>').appendTo(this.body);
			this.count = count;
			this.update_footer();
			this.filter_rows();
		}

		update_footer() {
			const { view, data, doc } = this;
			const parts = [__("Count: {0}", [this.count])];
			if (view.total) parts.push(view.total(data));
			if (view.amount)
				parts.push(
					`${__("Total")}: ${this.ui.money(view.amount(data, doc), data.currency)}`
				);
			this.footer.html(parts.join(" · "));
		}

		add_button() {
			const { view, doc, page } = this;
			if (view.fields) {
				page.set_primary_action(__("Add"), () => this.add_dialog(), "add");
			} else if (view === VIEWS.services) {
				if (frappe.model.can_create("Sales Invoice"))
					page.set_primary_action(
						__("New Service Invoice"),
						() => forecourt.shift.service_invoice(doc.name, () => this.load()),
						"add"
					);
			} else if (["credit_sales", "item_sales"].includes(view.table)) {
				// No entry method exists for these tables, so rows are added on the shift form. The
				// approval workflow decides who may edit that form.
				const roles = frappe.workflow.get_document_state_roles(
					doc.doctype,
					doc.approval_state
				);
				if (roles.some((role) => frappe.user_roles.includes(role)))
					page.set_primary_action(
						__("Add"),
						() => forecourt.shift.open_form(doc.name, view.table),
						"add"
					);
			}
		}

		get_rows() {
			const { view, doc } = this;
			return doc[view.table].filter((r) => !view.type || r.collection_type === view.type);
		}

		// A table, or one card per row on a phone. Read-only cells are refreshed after each save
		// without rebuilding the inputs, so the cursor stays where the user is typing.
		render_rows() {
			const { view, doc } = this;
			this.rows = this.get_rows();
			this.cells = [];
			this.notes = {};
			if (!this.rows.length) {
				this.body.append(this.ui.empty(__("No entries yet")));
				return;
			}
			const child = frappe.meta.get_docfield(doc.doctype, view.table).options;
			const columns = view.columns(doc).map((f) => frappe.meta.get_docfield(child, f));
			const numeric = (df) => ["Float", "Currency", "Percent"].includes(df.fieldtype);
			const mobile = frappe.is_mobile();
			const sticky = 'style="position: sticky; left: 0; background: var(--card-bg)"';
			const $holder = mobile
				? $("<div></div>").appendTo(this.body)
				: $(
						`<div class="table-responsive"><table class="table table-bordered table-sm text-nowrap"><thead><tr>${columns
							.map(
								(df, i) =>
									`<th class="${numeric(df) ? "text-right" : ""}" ${
										i ? "" : sticky
									}>${__(df.label)}</th>`
							)
							.join("")}</tr></thead><tbody></tbody></table></div>`
				  )
						.appendTo(this.body)
						.find("tbody");

			for (const row of this.rows) {
				const $row = $(mobile ? '<div class="frappe-card mb-3"></div>' : "<tr></tr>")
					.attr("data-row", row.name)
					.attr("data-cashier", row.cashier || "")
					.appendTo($holder);
				columns.forEach((df, i) => {
					const $cell = mobile
						? $(
								`<div class="d-flex justify-content-between align-items-center mb-2"><span class="text-muted">${__(
									df.label
								)}</span><div></div></div>`
						  )
								.appendTo($row)
								.children("div")
						: $(
								`<td class="${numeric(df) ? "text-right" : ""}" ${
									i ? "" : sticky
								}></td>`
						  ).appendTo($row);
					const editable =
						this.data.shift.editable && view.editable?.(df.fieldname, row);
					if (editable) this.make_input($cell, df, row);
					else this.cells.push({ $cell, df, name: row.name, first: !i });
				});
				const $entry = $row.find(
					"input[data-fieldname^=closing_], input[data-fieldname^=dip_]"
				);
				this.notes[row.name] = $('<div class="text-danger small"></div>').appendTo(
					$entry.length
						? $entry.first().closest("td, .d-flex > div")
						: $row.children().first()
				);
			}
			this.update_cells();
			if (this.data.shift.editable && view.editable) {
				this.body.find("input[data-pending]").first().focus();
			}
		}

		update_cells() {
			const rows = Object.fromEntries(this.get_rows().map((r) => [r.name, r]));
			for (const { $cell, df, name, first } of this.cells) {
				const row = rows[name];
				if (!row) continue;
				$cell.children(".value").remove();
				const $value = $('<span class="value"></span>').html(this.format(df, row));
				$cell.prepend($value);
				if (first) {
					$value.wrapInner('<a href="#"></a>').on("click", (e) => {
						e.preventDefault();
						this.row_details(row, this.view.title);
					});
				}
			}
			for (const [name, $note] of Object.entries(this.notes)) {
				$note.text(this.view.warning?.(rows[name]) || "");
			}
		}

		make_input($cell, df, row) {
			const cashier = df.fieldname === "cashier";
			const count = this.view === VIEWS["cash-count"];
			const number = ["Float", "Currency"].includes(df.fieldtype);
			const control = frappe.ui.form.make_control({
				parent: $("<div></div>")
					.css("min-width", number || cashier || df.fieldtype === "Link" ? "130px" : "")
					.appendTo($cell),
				only_input: true,
				render_input: true,
				df: {
					fieldname: df.fieldname,
					fieldtype: cashier ? "Select" : df.fieldtype,
					options: cashier
						? this.cashier_options()
						: df.fieldtype === "Link"
						? df.options
						: "",
					label: __(df.label),
					precision: df.precision,
					get_query:
						df.fieldname === "reason"
							? () => ({ filters: { applies_to_tank: 1, disabled: 0 } })
							: undefined,
					change: () => {
						const value = control.get_value();
						if (value === control.saved || (value == null && control.saved === ""))
							return;
						this.save(control, df.fieldname, row.name, value);
					},
				},
			});
			// A stored zero means "not entered", except for a cash count that was submitted.
			let value = row[df.fieldname];
			if (count) {
				const submitted = this.data.cashiers.find((c) => c.cashier === row.cashier);
				if (!submitted?.count_submitted) value = null;
			} else if (number && !value) value = null;
			control.saved = value ?? (number ? null : "");
			control.set_input(value);
			// A new shift stores each closing and dip equal to its opening, so those still need a
			// reading. The cursor starts in the first of them.
			const opening =
				df.fieldname === "dip_l"
					? row.opening_l
					: row[df.fieldname.replace("closing_", "opening_")];
			if (/^(closing_|dip_)/.test(df.fieldname) || count) {
				if (value == null || (!count && value === opening)) {
					control.$input.attr("data-pending", 1);
				}
			}
			control.$input?.attr(
				"aria-label",
				`${__(df.label)} ${row[this.view.columns(this.doc)[0]]}`
			);
			if (number) {
				// Clicking into a number selects it, so typing replaces the stored reading.
				let entered = false;
				control.$input
					.on("focus", () => (entered = true))
					.on("click", (e) => {
						if (entered) e.currentTarget.select();
						entered = false;
					});
				control.$input.addClass("text-right").on("keydown", (e) => {
					if (e.key !== "Enter") return;
					e.preventDefault();
					const same = this.body.find(`input[data-fieldname="${df.fieldname}"]:visible`);
					const next = same.get(same.index(e.currentTarget) + 1);
					if (next) next.focus();
					else e.currentTarget.blur();
				});
			}
		}

		// Saves run one after another: each one saves the whole shift on the server.
		save(control, fieldname, row_name, value) {
			const previous = control.saved;
			control.saved = value;
			this.queue = (this.queue || Promise.resolve()).then(async () => {
				const shift = this.doc.name;
				try {
					if (this.view === VIEWS["cash-count"]) {
						await this.save_count(shift, row_name, value);
					} else {
						await frappe.xcall(`${OPERATIONS}.${this.view.method}`, {
							shift,
							row: row_name,
							values: { [fieldname]: value },
						});
					}
					const [data, doc] = await Promise.all([
						frappe.xcall("forecourt.api.shift_workspace.get_shift_workspace", {
							station: this.scope.station,
							shift,
							documents: 0,
						}),
						frappe.db.get_doc("Forecourt Shift", shift),
					]);
					if (this.doc.name !== shift) return;
					Object.assign(this, { data, doc });
					this.page.set_indicator(...forecourt.shift.indicator(doc.status));
					this.update_cells();
					this.update_footer();
					frappe.show_alert({ message: __("Saved"), indicator: "green" }, 2);
				} catch (e) {
					// The server has shown the reason. Put the stored value back.
					control.saved = previous;
					control.set_input(previous);
				}
			});
			return this.queue;
		}

		async save_count(shift, row_name, value) {
			const { cashier } = this.doc.cashiers.find((r) => r.name === row_name);
			const counts = this.doc.cash_counts.filter((r) => r.cashier === cashier);
			if (counts.length > 1 || counts.some((r) => r.denomination)) {
				const replace = await new Promise((resolve) =>
					frappe.confirm(
						__("This replaces {0} detailed count rows with one total. Continue?", [
							counts.length,
						]),
						() => resolve(true),
						() => resolve(false)
					)
				);
				if (!replace) throw new Error("cancelled");
			}
			await frappe.xcall(`${SALES_CASH}.save_cash_count`, {
				shift,
				cashier,
				cash_counted: value ?? 0,
			});
		}

		add_dialog() {
			const { view, doc } = this;
			const docfield = (field) => {
				const { label, fieldtype, options } = frappe.meta.get_docfield(
					"Shift Collection",
					field.fieldname
				);
				return { label: __(label), fieldtype, options, ...field };
			};
			const save = async (again) => {
				const values = dialog.get_values();
				if (!values) return;
				dialog.disable_primary_action();
				try {
					await frappe.xcall(`${SALES_CASH}.add_collection`, {
						shift: doc.name,
						values: { ...values, collection_type: view.type },
					});
				} catch (e) {
					return;
				} finally {
					dialog.enable_primary_action();
				}
				this.last_cashier = values.cashier;
				frappe.show_alert({ message: __("Saved"), indicator: "green" });
				dialog.hide();
				await this.load();
				if (again) this.add_dialog();
			};
			const dialog = new frappe.ui.Dialog({
				title: view.title,
				fields: [
					{
						...docfield({ fieldname: "cashier" }),
						fieldtype: "Select",
						options: this.cashier_options(),
						default: this.last_cashier,
						reqd: 1,
					},
					...view.fields().map(docfield),
					{ ...docfield({ fieldname: "amount" }), options: "", reqd: 1 },
				],
				primary_action_label: __("Save"),
				primary_action: () => save(false),
				secondary_action_label: __("Save and Add Another"),
				secondary_action: () => save(true),
			});
			dialog.show();
		}

		render_services() {
			const { ui } = this;
			const { rows } = this.data.service_invoices;
			this.body.append(
				rows.length
					? ui.table(
							[
								{
									label: __("Invoice"),
									value: (r) =>
										frappe.utils.get_form_link("Sales Invoice", r.name, true),
								},
								{
									label: __("Cashier"),
									value: (r) => ui.esc(r.cashier_name || r.cashier),
								},
								{ label: __("Vehicle"), value: (r) => ui.esc(r.vehicle) },
								{ label: __("Driver"), value: (r) => ui.esc(r.driver) },
								{
									label: __("Total"),
									align: "right",
									value: (r) => ui.money(r.total, this.data.currency),
								},
							],
							rows
					  )
					: ui.empty(__("No entries yet"))
			);
		}

		filter_rows() {
			const cashier =
				this.cashier_filter.$wrapper.is(":visible") && this.cashier_filter.get_value();
			const text = (this.search.get_value() || "").toLowerCase();
			this.body.find("[data-row]").each((i, el) => {
				const match =
					(!cashier || !el.dataset.cashier || el.dataset.cashier === cashier) &&
					(!text || el.textContent.toLowerCase().includes(text));
				$(el).toggle(match);
			});
		}

		async check_openings() {
			const r = await frappe.xcall(`${OPERATIONS}.get_opening_source`, {
				shift: this.doc.name,
			});
			const { esc } = this.ui;
			const different = r.rows
				.filter((x) => !x.matches)
				.map((x) => `<li>${esc(x.nozzle)}: ${esc(x.differences.join(", "))}</li>`);
			frappe.msgprint({
				title: __("Opening Readings"),
				message: `<p>${esc(__("Openings come from: {0}.", [r.source]))}</p>${
					r.all_match
						? __("Every opening matches its source.")
						: `${__("These nozzles differ from the source:")}<ul>${different.join(
								""
						  )}</ul>`
				}`,
			});
		}
	}
}

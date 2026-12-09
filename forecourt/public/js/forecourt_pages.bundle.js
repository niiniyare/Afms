// Shared helpers for the Forecourt Desk pages (Overview, Operations, Sales & Cash).
// Native Frappe components only: page fields, dialogs, tables, indicator pills.

frappe.provide("forecourt.ui");

(function () {
	const esc = (value) => frappe.utils.escape_html(value == null ? "" : String(value));

	// Links are server-built {route, options}. They are registered per render and bound once.
	class Links {
		constructor() {
			this.items = [];
		}
		html(label, link, cls = "") {
			if (!link) return esc(label);
			this.items.push(link);
			return `<a href="#" class="fc-link ${cls}" data-fc-link="${
				this.items.length - 1
			}">${esc(label)}</a>`;
		}
		bind($root) {
			$root.off("click.fc").on("click.fc", "a.fc-link", (e) => {
				e.preventDefault();
				const link = this.items[$(e.currentTarget).data("fc-link")];
				if (!link) return;
				frappe.route_options = Object.assign({}, link.options || {});
				frappe.set_route(...link.route);
			});
		}
	}

	function money(value, currency) {
		return format_currency(value || 0, currency);
	}

	function qty(value, digits = 3) {
		return format_number(value || 0, null, digits);
	}

	function pill(text, colour) {
		return `<span class="indicator-pill ${colour || "gray"}">${esc(text)}</span>`;
	}

	// columns: [{label, value(row) -> html, align}], rows: [], totals: optional array of html cells
	function table(columns, rows, totals) {
		const head = columns
			.map(
				(c) =>
					`<th class="${c.align === "right" ? "text-right" : ""}">${esc(c.label)}</th>`
			)
			.join("");
		const body = rows
			.map(
				(row) =>
					"<tr>" +
					columns
						.map(
							(c) =>
								`<td class="${c.align === "right" ? "text-right" : ""}">${c.value(
									row
								)}</td>`
						)
						.join("") +
					"</tr>"
			)
			.join("");
		const foot = totals
			? "<tfoot><tr>" +
			  totals
					.map(
						(cell, i) =>
							`<th class="${
								columns[i].align === "right" ? "text-right" : ""
							}">${cell}</th>`
					)
					.join("") +
			  "</tr></tfoot>"
			: "";
		return `<div class="table-responsive"><table class="table table-bordered table-sm"><thead><tr>${head}</tr></thead><tbody>${body}</tbody>${foot}</table></div>`;
	}

	function empty(text) {
		return `<p class="text-muted">${esc(text)}</p>`;
	}

	function section(title, body, actions) {
		return `<div class="frappe-card fc-section" style="margin-bottom:var(--margin-lg)">
			<div class="d-flex justify-content-between align-items-center" style="margin-bottom:var(--margin-md)">
				<h5 class="m-0">${esc(title)}</h5><div>${actions || ""}</div>
			</div>${body}</div>`;
	}

	// Station selector. Single-station users get none; the server decides the scope.
	function scope(page, { allowAll, onChange }) {
		return frappe.call({ method: "forecourt.api.scope.get_scope" }).then((r) => {
			const info = r.message;
			const state = { station: null, info };
			if (!info.stations.length) {
				state.station = null;
				return state;
			}
			const names = info.stations.map((s) => s.name);
			state.station = info.show_selector ? (allowAll ? "All" : names[0]) : names[0];
			if (info.show_selector) {
				page.add_field({
					fieldname: "station",
					label: __("Station"),
					fieldtype: "Select",
					options: (allowAll ? ["All"] : []).concat(names).join("\n"),
					default: state.station,
					change() {
						const value = this.get_value();
						if (value && value !== state.station) {
							state.station = value;
							onChange();
						}
					},
				});
			}
			return state;
		});
	}

	function shiftField(page, onChange) {
		const state = { shift: null, field: null };
		state.field = page.add_field({
			fieldname: "shift",
			label: __("Shift"),
			fieldtype: "Select",
			options: "",
			change() {
				const value = this.get_value();
				if (value && value !== state.shift) {
					state.shift = value;
					onChange();
				}
			},
		});
		state.set = (shifts, current) => {
			state.field.df.options = shifts.map((s) => ({
				value: s.name,
				label: s.label || s.name,
			}));
			state.field.refresh();
			state.shift = current;
			state.field.set_value(current || "");
		};
		return state;
	}

	function newShiftDialog(station, done) {
		const dialog = new frappe.ui.Dialog({
			title: __("New Shift"),
			fields: [
				{
					fieldname: "station",
					fieldtype: "Link",
					options: "Station",
					label: __("Station"),
					reqd: 1,
					read_only: 1,
					default: station,
				},
				{
					fieldname: "shift_template",
					fieldtype: "Link",
					options: "Forecourt Shift Template",
					label: __("Shift Template"),
					reqd: 1,
					get_query: () => ({ filters: { station, active: 1 } }),
				},
				{ fieldname: "shift_date", fieldtype: "Date", label: __("Shift Date"), reqd: 1 },
				{ fieldname: "notice", fieldtype: "HTML" },
			],
			primary_action_label: __("Create"),
			primary_action(values) {
				dialog.disable_primary_action();
				frappe.call({
					method: "forecourt.forecourt_shift.create.create_shift",
					args: {
						station,
						shift_template: values.shift_template,
						shift_date: values.shift_date,
					},
					callback(r) {
						if (!r.exc && r.message) {
							dialog.hide();
							done(r.message.shift);
						} else {
							dialog.enable_primary_action();
						}
					},
					error: () => dialog.enable_primary_action(),
				});
			},
		});
		frappe.call({
			method: "forecourt.forecourt_shift.create.get_new_shift_defaults",
			args: { station },
			callback(r) {
				const d = r.message || {};
				if (d.next_template) dialog.set_value("shift_template", d.next_template);
				if (d.next_date) dialog.set_value("shift_date", d.next_date);
				const drafts = d.open_drafts || [];
				if (drafts.length) {
					const items = drafts
						.map(
							(x) =>
								`<li><a href="${frappe.utils.get_form_link(
									"Forecourt Shift",
									x.name
								)}">${esc(x.name)}</a></li>`
						)
						.join("");
					dialog
						.get_field("notice")
						.$wrapper.html(
							`<div class="alert alert-warning">${esc(
								d.draft_message
							)}<ul class="mb-0">${items}</ul></div>`
						);
					dialog.disable_primary_action();
				} else if (d.previous_shift_label) {
					dialog
						.get_field("notice")
						.$wrapper.html(
							`<p class="text-muted small">${esc(d.previous_shift_label)}</p>`
						);
				}
			},
		});
		dialog.show();
	}

	// Tab nav HTML. Returns HTML string; call bindTabs($root) after inserting.
	// tabList: [{id, label}], activeId: string (defaults to first)
	function tabNav(tabList, activeId) {
		const id = activeId || (tabList[0] && tabList[0].id);
		const items = tabList
			.map(
				(t) =>
					`<li class="nav-item"><a href="#" class="nav-link fc-tab-link ${
						t.id === id ? "active" : ""
					}" data-fc-tab="${esc(t.id)}">${esc(t.label)}</a></li>`
			)
			.join("");
		return `<ul class="nav nav-tabs fc-tabs" style="margin-bottom:var(--margin-md)">${items}</ul>`;
	}

	Object.assign(forecourt.ui, {
		esc,
		Links,
		money,
		qty,
		pill,
		table,
		empty,
		section,
		scope,
		shiftField,
		newShiftDialog,
		tabNav,
	});
})();

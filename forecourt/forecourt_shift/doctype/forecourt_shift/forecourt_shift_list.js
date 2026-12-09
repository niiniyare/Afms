frappe.listview_settings["Forecourt Shift"] = {
	add_fields: ["status"],
	has_indicator_for_draft: 1,
	before_render() {
		// The workflow runs on approval_state; show the shift status in the list instead.
		const workflow = frappe.workflow.workflows["Forecourt Shift"];
		if (!workflow) return;
		frappe.workflow.avoid_status_override["Forecourt Shift"] = workflow.states.map(
			(row) => row.state
		);
	},
	get_indicator(doc) {
		return [...forecourt.shift.indicator(doc.status), `status,=,${doc.status}`];
	},
	primary_action() {
		forecourt.shift.new_shift();
	},
};

frappe.query_reports["Monthly Station Report"] = {
	filters: [
		forecourt.report_filters.company(),
		forecourt.report_filters.station({ reqd: 1 }),
		...forecourt.report_filters.period(),
	],
	onload(report) {
		forecourt.report_filters.setup_period_handler(report);
	},
	formatter(value, row, column, data, default_formatter) {
		if (data && data.bold && column.fieldname === "posting_date") {
			return `<strong>${__("Total")}</strong>`;
		}
		return default_formatter(value, row, column, data);
	},
};

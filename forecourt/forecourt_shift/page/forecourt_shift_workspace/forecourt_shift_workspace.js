/* Canonical workspace route is /desk/station-operations */
frappe.pages["forecourt-shift-workspace"].on_page_load = function () {
	frappe.set_route("station-operations");
};

frappe.pages["forecourt-shift-workspace"].on_page_show = function () {
	frappe.set_route("station-operations");
};

app_name = "forecourt"
app_title = "Forecourt Management"
app_publisher = "niiniyare"
app_description = "Forecourt (fuel station) management on Frappe/ERPNext"
app_email = "sirburhaan@gmail.com"
app_license = "mit"

required_apps = ["erpnext"]

fixtures = [
	# Custom fields added by FMS — filtered to FMS modules so other apps' fields are not touched
	{
		"dt": "Custom Field",
		"filters": [
			[
				"module",
				"in",
				[
					"Forecourt Setup",
					"Wetstock",
					"Forecourt Shift",
					"Forecourt Finance",
					"Forecourt Integrations",
				],
			]
		],
	},
	{
		"dt": "Property Setter",
		"filters": [
			[
				"module",
				"in",
				[
					"Forecourt Setup",
					"Wetstock",
					"Forecourt Shift",
					"Forecourt Finance",
					"Forecourt Integrations",
				],
			]
		],
	},
	# Roles (catalogue 2.2)
	{
		"dt": "Role",
		"filters": [
			[
				"name",
				"in",
				[
					# Operational roles
					"Business Executive",
					"Station Manager",
					"Assistant Station Manager",
					"Forecourt Supervisor",
					"Forecourt Sales Operator",
					"Site Cashier",
					"Station Accountant",
					"Integration Service Account",
					# Management and oversight roles
					"Area Manager",
					"Forecourt Administrator",
					"Forecourt Accountant",
					"Forecourt Director",
					"Forecourt Investor",
				],
			]
		],
	},
	# Workflow and workflow states/actions for FMS DocTypes
	{
		"dt": "Workflow State",
		"filters": [
			[
				"name",
				"in",
				[
					"Draft",
					"Pending Director Approval",
					"Approved",
					"Applied",
					"Rejected",
					"Pending Approval",
					"Not Required",
				],
			]
		],
	},
	{
		"dt": "Workflow Action Master",
		"filters": [
			[
				"name",
				"in",
				["Submit for Approval", "Approve", "Apply", "Reject"],
			]
		],
	},
	{
		"dt": "Workflow",
		"filters": [
			[
				"name",
				"in",
				["Shift Correction Approval", "Forecourt Shift Approval", "Fuel Price Change Approval"],
			]
		],
	},
	# FMS stock entry types
	{"dt": "Stock Entry Type", "filters": [["name", "like", "Fuel %"]]},
	# Station as an accounting dimension
	{"dt": "Accounting Dimension", "filters": [["document_type", "=", "Station"]]},
	# Station Group root seed record
	{"dt": "Station Group", "filters": [["name", "=", "All Station Groups"]]},
	# FMS number cards, dashboard charts and workspaces
	{"dt": "Number Card", "filters": [["name", "like", "FMS - %"]]},
	{"dt": "Dashboard Chart", "filters": [["name", "like", "FMS - %"]]},
	{
		"dt": "Workspace",
		"filters": [
			[
				"name",
				"in",
				[
					"Forecourt",
					"Shifts",
					"Wetstock",
					"Forecourt Finance",
					"Forecourt Operations",
					"Forecourt Group",
					"Forecourt Setup",
				],
			]
		],
	},
	# Reference master seed records (catalogue 4.4)
	{
		"dt": "Variance Reason",
		"filters": [
			[
				"name",
				"in",
				[
					"Dip error",
					"Suspected leak",
					"Suspected theft",
					"Meter fault",
					"Temperature",
					"Delivery",
					"Counting error",
					"Drive-off (cashier)",
					"Spillage (tank)",
					"Unknown",
				],
			],
		],
	},
]

add_to_apps_screen = [
	{
		"name": "forecourt",
		"title": "FMS",
		"logo": "/assets/forecourt/images/fms-logo.png",
		"route": "/app/forecourt",
	}
]

# The dock, the rail down the left of the desk, is a document rather than a hook. Author it in
# Manage Dock on a developer-mode site and press Export to App, and it is written to
# `forecourt/dock/forecourt/forecourt.json` for git to carry. An app that ships none has no
# rail: its sidebar gets a switcher in the header instead.
#
# A companion app, one that extends a host app rather than standing on its own, says so with
# `mount_on` on that same record, and its entries are appended to the host's rail. Mounting keeps
# the companion off the apps screen, so it takes precedence over any add_to_apps_screen above.

# Boot
# ----
# Extend the boot session payload sent to every client on login.
extend_bootinfo = "forecourt.boot.get_bootinfo"

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/forecourt/css/forecourt.css"
app_include_js = [
	"/assets/forecourt/js/station_default.js",
	"/assets/forecourt/js/report_filters.js",
	"/assets/forecourt/js/forecourt_pages.js",
]

# include js, css files in header of web template
# web_include_css = "/assets/forecourt/css/forecourt.css"
# web_include_js = "/assets/forecourt/js/forecourt.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "forecourt/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_kanban_js = {"doctype" : "public/js/doctype_kanban.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "forecourt/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# automatically load and sync documents of this doctype from downstream apps
# importable_doctypes = [doctype_1]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "forecourt.utils.jinja_methods",
# 	"filters": "forecourt.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "forecourt.install.before_install"
after_install = "forecourt.install.after_install"
after_migrate = "forecourt.install.after_migrate"

# Uninstallation
# ------------

# before_uninstall = "forecourt.uninstall.before_uninstall"
# after_uninstall = "forecourt.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "forecourt.utils.before_app_install"
# after_app_install = "forecourt.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "forecourt.utils.before_app_uninstall"
# after_app_uninstall = "forecourt.utils.after_app_uninstall"

# Build
# ------------------
# To hook into the build process

# after_build = "forecourt.build.after_build"

# To hook into the build process of other apps
# The list of apps being built is passed as an argument

# after_app_build = "forecourt.build.after_app_build"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "forecourt.notifications.get_notification_config"

# Awesome Bar
# -----------
# Extra search results: list of dicts with label, description, route, index.
# route: ["List", "ToDo"], "/desk/docs/some/page", or "https://example.com"
# awesomebar_search = ["forecourt.search.awesomebar_results"]

# Permissions
# -----------
# Permissions evaluated in scripted ways

permission_query_conditions = {
	"Station Group": "forecourt.forecourt_setup.doctype.station_group.station_group.permission_query_conditions",
	# Station-level row filtering (design guide 14.2)
	"Station": "forecourt.permissions.station_query",
	"Fuel Tank": "forecourt.permissions.fuel_tank_query",
	"Pump": "forecourt.permissions.pump_query",
	"Island": "forecourt.permissions.island_query",
	"Nozzle": "forecourt.permissions.nozzle_query",
	"Tank Calibration Chart": "forecourt.permissions.tank_calibration_chart_query",
	"Meter Change": "forecourt.permissions.meter_change_query",
	"Tank Dip": "forecourt.permissions.tank_dip_query",
	"Forecourt Incident": "forecourt.permissions.forecourt_incident_query",
	"Tank Transfer": "forecourt.permissions.tank_transfer_query",
	"Forecourt Shift Template": "forecourt.permissions.forecourt_shift_template_query",
	"Fuel Price Change": "forecourt.permissions.fuel_price_change_query",
	"Forecourt Shift": "forecourt.permissions.forecourt_shift_query",
	"Shift Correction": "forecourt.permissions.shift_correction_query",
	"Wetstock Ledger Entry": "forecourt.permissions.wetstock_ledger_entry_query",
	"Nozzle Ledger Entry": "forecourt.permissions.nozzle_ledger_entry_query",
	"Sales Ledger Entry": "forecourt.permissions.sales_ledger_entry_query",
	"Cashier Ledger Entry": "forecourt.permissions.cashier_ledger_entry_query",
}

has_permission = {
	"Station Group": "forecourt.forecourt_setup.doctype.station_group.station_group.has_permission",
	# Single generic handler for all station-carrying FMS DocTypes (design guide 14.2)
	"Station": "forecourt.permissions.has_station_permission",
	"Fuel Tank": "forecourt.permissions.has_station_permission",
	"Pump": "forecourt.permissions.has_station_permission",
	"Island": "forecourt.permissions.has_station_permission",
	"Nozzle": "forecourt.permissions.has_station_permission",
	"Tank Calibration Chart": "forecourt.permissions.has_station_permission",
	"Meter Change": "forecourt.permissions.has_station_permission",
	"Tank Dip": "forecourt.permissions.has_station_permission",
	"Forecourt Incident": "forecourt.permissions.has_station_permission",
	"Tank Transfer": "forecourt.permissions.has_station_permission",
	"Forecourt Shift Template": "forecourt.permissions.has_station_permission",
	"Fuel Price Change": "forecourt.permissions.has_station_permission",
	"Forecourt Shift": "forecourt.permissions.has_station_permission",
	"Shift Correction": "forecourt.permissions.has_station_permission",
	"Wetstock Ledger Entry": "forecourt.permissions.has_station_permission",
	"Nozzle Ledger Entry": "forecourt.permissions.has_station_permission",
	"Sales Ledger Entry": "forecourt.permissions.has_station_permission",
	"Cashier Ledger Entry": "forecourt.permissions.has_station_permission",
}

# Document Events
# ---------------
# Hook on document methods and events

doc_events = {
	"Purchase Receipt": {
		"validate": "forecourt.wetstock.grn_hooks.validate_purchase_receipt",
		"on_submit": "forecourt.wetstock.grn_hooks.on_submit_purchase_receipt",
		"on_cancel": "forecourt.wetstock.grn_hooks.on_cancel_purchase_receipt",
	},
	"Stock Entry": {
		"validate": "forecourt.wetstock.stock_entry_hooks.validate_stock_entry",
		"on_cancel": "forecourt.wetstock.stock_entry_hooks.on_cancel_stock_entry",
	},
	"Sales Invoice": {
		"validate": [
			"forecourt.forecourt_shift.price_hooks.set_fuel_price_on_invoice",
			"forecourt.forecourt_shift.service_invoice.validate_service_invoice",
		],
		"on_submit": "forecourt.forecourt_integrations.fiscal_hooks.on_submit_sales_invoice",
		"on_cancel": [
			"forecourt.forecourt_integrations.fiscal_hooks.on_cancel_sales_invoice",
			"forecourt.forecourt_shift.cancel_guards.on_cancel_native",
		],
	},
	"POS Invoice": {
		"validate": "forecourt.forecourt_shift.price_hooks.set_fuel_price_on_invoice",
	},
	"Payment Entry": {
		"on_cancel": "forecourt.forecourt_shift.cancel_guards.on_cancel_native",
	},
	"Delivery Note": {
		"on_cancel": "forecourt.forecourt_shift.cancel_guards.on_cancel_native",
	},
	"Journal Entry": {
		"on_cancel": "forecourt.forecourt_shift.cancel_guards.on_cancel_native",
	},
	"Stock Reconciliation": {
		"on_cancel": "forecourt.forecourt_shift.cancel_guards.on_cancel_native",
	},
}

doctype_js = {
	"Purchase Receipt": "public/js/purchase_receipt.js",
	"Forecourt Shift": "public/js/forecourt_shift.js",
}

# Scheduled Tasks
# ---------------

scheduler_events = {
	"daily": [
		"forecourt.forecourt_setup.report.fms_health.fms_health.send_daily",
	],
}

# Testing
# -------

# before_tests = "forecourt.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# extend_doctype_class = {
# 	"Task": "forecourt.custom.task.CustomTaskMixin"
# }

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "forecourt.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "forecourt.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["forecourt.utils.before_request"]
# after_request = ["forecourt.utils.after_request"]

# Job Events
# ----------
# before_job = ["forecourt.utils.before_job"]
# after_job = ["forecourt.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"forecourt.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []

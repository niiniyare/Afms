"""Desk UI tests for the Forecourt sidebar, the Overview and Shift Entry pages, and the
Forecourt Shift form and list.

These drive a real browser against a running site, so they are NOT part of
`bench run-tests` (unit and integration). They skip themselves unless configured.

Run against a disposable test site:

	bench --site test_fms serve --port 8011
	FMS_UI_PASSWORD=... FMS_UI_USERS=manager=a@x,accountant=b@x \
		python -m unittest discover -s apps/forecourt/ui_tests -v

Environment:
	FMS_UI_URL            base URL (default http://localhost:8011)
	FMS_UI_PASSWORD       password of every test user (required, never stored in the repository)
	FMS_UI_USERS          role=login pairs, comma separated. Roles used: manager (Station Manager,
	                      required), assistant (Assistant Station Manager), accountant (Station
	                      Accountant). Each user is limited to FMS_UI_STATION by a User Permission.
	FMS_UI_STATION        station with an open shift (Open or Counting) (default KE-NBO-ALPHA)
	FMS_UI_OTHER_STATION  a station the test users may not see (default KE-NBO-BRAVO)
	FMS_UI_CLOSED_SHIFT   a closed shift at FMS_UI_STATION, for the read-only test (optional)
	FMS_UI_WRITE          set to 1 to also run the test that saves a meter reading and puts it back

Needs the `playwright` Python package and a Chromium it can launch.
"""

from __future__ import annotations

import json
import os
import unittest

try:
	from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover
	sync_playwright = None

BASE = os.environ.get("FMS_UI_URL", "http://localhost:8011")
PASSWORD = os.environ.get("FMS_UI_PASSWORD")
USERS = dict(pair.split("=", 1) for pair in os.environ.get("FMS_UI_USERS", "").split(",") if "=" in pair)
STATION = os.environ.get("FMS_UI_STATION", "KE-NBO-ALPHA")
OTHER_STATION = os.environ.get("FMS_UI_OTHER_STATION", "KE-NBO-BRAVO")
CLOSED_SHIFT = os.environ.get("FMS_UI_CLOSED_SHIFT")
WRITE = os.environ.get("FMS_UI_WRITE") == "1"

SECTIONS = ["Fuel", "Sales & Cash", "Accounts", "Review", "Reports", "Setup"]
VIEWS = {
	"meters": "Meter Readings",
	"dips": "Closing Dips",
	"mobile-money": "Mobile Money",
	"cards": "Cards",
	"vouchers": "Vouchers",
	"credit-slips": "Credit Slips",
	"item-sales": "Item Sales",
	"services": "Service Invoices",
	"expenses": "Expenses",
	"debt-receipts": "Debt Receipts",
	"drops": "Cash Drops",
	"cash-count": "Cash Count",
}
# Views whose rows are typed on the page while the shift is open.
ENTRY_FIELDS = {"meters": "closing_elec_cash", "dips": "dip_l", "cash-count": "cash_counted"}
VIEWPORTS = {"desktop": (1440, 900), "tablet": (820, 1180), "phone": (390, 844)}

SCREEN = "$('.page-container:visible')[0].screen"
# Console noise that is not a page defect: no socket.io server, missing favicon, and the
# SVG path warning Frappe's chart library prints for a chart with no data, and the error Frappe's
# query report raises while a required filter is still empty.
IGNORED = ("socket", "favicon", "attribute d: Expected number", "Filter missing")
# Inputs a user can type into; Check values in read-only cells render as disabled checkboxes.
ENTRY_INPUTS = ".page-container:visible [data-row] input:not([disabled])"


@unittest.skipIf(sync_playwright is None, "playwright is not installed")
@unittest.skipIf(not PASSWORD or "manager" not in USERS, "FMS_UI_PASSWORD or manager user not set")
class DeskPageTests(unittest.TestCase):
	@classmethod
	def setUpClass(cls) -> None:
		cls.pw = sync_playwright().start()
		cls.browser = cls.pw.chromium.launch()

	@classmethod
	def tearDownClass(cls) -> None:
		cls.browser.close()
		cls.pw.stop()

	# ---- helpers ----

	def login(self, role: str = "manager", viewport: str = "desktop"):
		if role not in USERS:
			self.skipTest(f"no {role} user in FMS_UI_USERS")
		width, height = VIEWPORTS[viewport]
		ctx = self.browser.new_context(viewport={"width": width, "height": height})
		self.addCleanup(ctx.close)
		reply = ctx.request.post(f"{BASE}/api/method/login", form={"usr": USERS[role], "pwd": PASSWORD})
		self.assertTrue(reply.ok, f"login failed for {role}")
		page = ctx.new_page()
		self.errors: list[str] = []
		page.on("pageerror", lambda e: any(s in str(e) for s in IGNORED) or self.errors.append(str(e)))
		page.on(
			"console",
			lambda m: m.type == "error"
			and not any(s in (m.text + str(m.location)) for s in IGNORED)
			and self.errors.append(m.text),
		)
		page.on(
			"response",
			lambda r: r.status >= 400
			and "/api/" in r.url
			and not any(s in r.url for s in IGNORED)
			and self.errors.append(f"{r.status} {r.url}"),
		)
		return page

	def go(self, page, route: str) -> None:
		page.goto(f"{BASE}/desk/{route}")
		page.wait_for_load_state("networkidle")
		page.wait_for_timeout(800)

	def screen(self, page, expression: str):
		return page.evaluate(f"{SCREEN}.{expression}")

	def call(self, page, method: str, **args):
		"""Call a whitelisted method as the logged-in user; returns (status, message)."""
		reply = page.request.post(
			f"{BASE}/api/method/{method}",
			form={k: json.dumps(v) if isinstance(v, dict | list) else v for k, v in args.items()},
			headers={"X-Frappe-CSRF-Token": page.evaluate("frappe.csrf_token")},
		)
		return reply.status, (reply.json() if reply.ok else None)

	def no_sideways_scroll(self, page) -> None:
		width = page.evaluate("document.documentElement.scrollWidth")
		self.assertLessEqual(width, page.viewport_size["width"], "page scrolls sideways")

	# ---- navigation ----

	def test_sidebar_has_the_spec_sections_and_every_link_opens(self) -> None:
		page = self.login()
		self.go(page, "forecourt-overview")
		labels = page.evaluate(
			"[...document.querySelectorAll('.body-sidebar .sidebar-item-label')].map(x => x.textContent.trim())"
		)
		for label in ["Overview", *SECTIONS, *VIEWS.values()]:
			if label == "Vouchers":  # reached from the Sales & Cash page menu, not the sidebar
				continue
			self.assertIn(label, labels)
		hrefs = page.evaluate(
			"[...new Set([...document.querySelectorAll('.body-sidebar a.item-anchor[href]')]"
			".map(a => a.getAttribute('href')).filter(h => h.startsWith('/desk/')))]"
		)
		self.assertGreater(len(hrefs), 40)
		for href in hrefs:
			with self.subTest(href=href):
				page.goto(BASE + href)
				page.wait_for_load_state("networkidle")
				self.assertFalse(
					page.locator(".page-container:visible .page-card-head:has-text('Not')").count(),
					"page not found or not permitted",
				)
		self.assertEqual(self.errors, [])

	def test_sidebar_entry_links_stay_in_the_tab_and_keep_the_view(self) -> None:
		page = self.login()
		self.go(page, "forecourt-overview")
		for view, title in (("dips", "Closing Dips"), ("cards", "Cards")):
			page.locator(".body-sidebar .item-anchor", has_text=title).first.click()
			page.wait_for_url(f"**/desk/shift-entry?view={view}")
			page.wait_for_timeout(800)
			self.assertEqual(len(page.context.pages), 1)
			self.assertIn(title, page.locator(".page-container:visible .page-title").inner_text())
		page.reload()
		page.wait_for_load_state("networkidle")
		self.assertIn("Cards", page.locator(".page-container:visible .page-title").inner_text())

	# ---- Overview ----

	def test_overview_shows_the_current_shift_and_its_sections(self) -> None:
		page = self.login()
		self.go(page, "forecourt-overview")
		doc = self.screen(page, "doc")
		self.assertEqual(doc["station"], STATION)
		self.assertIn(doc["status"], ("Open", "Counting"), "FMS_UI_STATION needs an open shift")
		headings = page.locator(".page-container:visible .fc-section h5").all_inner_texts()
		for heading in ("Sales by Product", "Meters", "Cashiers", "Tanks", "Before You Can Close"):
			self.assertIn(heading, headings)
		self.assertEqual(
			page.locator(".page-container:visible .primary-action").inner_text().strip(), "Reconcile"
		)
		self.assertEqual(self.errors, [])

	def test_overview_business_figures_come_from_get_overview(self) -> None:
		page = self.login()
		self.go(page, "forecourt-overview")
		page.evaluate("$('.page-container:visible .dropdown-item:contains(Business Figures)')[0].click()")
		page.wait_for_load_state("networkidle")
		page.wait_for_timeout(800)
		headings = page.locator(".page-container:visible .fc-section h5").all_inner_texts()
		self.assertIn("Stations", headings)
		self.assertIn("Fuel Loss This Month", headings)
		self.assertEqual(self.errors, [])

	# ---- Shift Entry ----

	def test_every_shift_entry_view_renders_rows_or_the_empty_state(self) -> None:
		page = self.login()
		for view, title in VIEWS.items():
			with self.subTest(view=view):
				self.go(page, f"shift-entry?view={view}")
				self.assertIn(title, page.locator(".page-container:visible .page-title").inner_text())
				body = page.locator(".page-container:visible .layout-main")
				has_rows = body.locator("table tbody tr, [data-row]").count() > 0
				self.assertTrue(has_rows or body.get_by_text("No entries yet").count())
				self.assertIn("Count:", body.inner_text())
		self.assertEqual(self.errors, [])

	def test_entry_columns_are_fields_of_the_child_doctype(self) -> None:
		page = self.login()
		for view in ENTRY_FIELDS:
			with self.subTest(view=view):
				self.go(page, f"shift-entry?view={view}")
				fields = page.evaluate(
					"$('.page-container:visible [data-row] [data-fieldname]').get()"
					".map(x => x.dataset.fieldname)"
				)
				child = page.evaluate(
					f"frappe.meta.get_docfield('Forecourt Shift', {SCREEN}.view.table).options"
				)
				known = page.evaluate("d => frappe.get_meta(d).fields.map(f => f.fieldname)", child)
				self.assertTrue(fields)
				self.assertFalse(set(fields) - set(known), f"unknown fields in {view}")

	def test_editable_views_start_in_the_first_missing_reading(self) -> None:
		page = self.login()
		self.go(page, "shift-entry?view=meters")
		self.assertTrue(self.screen(page, "data.shift.editable"))
		self.assertEqual(page.evaluate("document.activeElement.dataset.fieldname"), "closing_elec_cash")
		inputs = page.locator(".page-container:visible input[data-fieldname=closing_elec_cash]")
		self.assertEqual(inputs.count(), len(self.screen(page, "doc.meter_readings")))
		self.assertEqual(page.evaluate("document.activeElement.getAttribute('inputmode')"), "decimal")

	def test_add_dialog_uses_shift_collection_fields(self) -> None:
		page = self.login()
		self.go(page, "shift-entry?view=mobile-money")
		page.locator(".page-container:visible .primary-action").click()
		page.wait_for_function("window.cur_dialog && cur_dialog.display")
		fields = page.evaluate(
			"cur_dialog.fields.map(f => f.fieldname).filter(f => f && !f.startsWith('__'))"
		)
		self.assertEqual(fields, ["cashier", "provider", "reference", "amount"])
		known = page.evaluate("frappe.get_meta('Shift Collection').fields.map(f => f.fieldname)")
		self.assertFalse(set(fields) - set(known))
		self.assertEqual(
			page.evaluate("cur_dialog.get_secondary_btn().text().trim()"), "Save and Add Another"
		)

	@unittest.skipUnless(WRITE, "FMS_UI_WRITE=1 saves a meter reading and puts it back")
	def test_meter_reading_saves_through_the_server_and_enter_moves_down(self) -> None:
		page = self.login()
		self.go(page, "shift-entry?view=meters")
		rows = self.screen(page, "doc.meter_readings")
		first = page.locator(".page-container:visible input[data-fieldname=closing_elec_cash]").first
		original = rows[0]["closing_elec_cash"]
		first.fill(str(original + 10))
		page.keyboard.press("Enter")
		page.wait_for_load_state("networkidle")
		page.wait_for_timeout(1500)
		if len(rows) > 1:
			self.assertEqual(page.evaluate("document.activeElement.dataset.fieldname"), "closing_elec_cash")
		stored = page.evaluate(
			"([shift, row]) => frappe.db.get_doc('Forecourt Shift', shift)"
			".then(d => d.meter_readings.find(r => r.name === row).closing_elec_cash)",
			[self.screen(page, "doc.name"), rows[0]["name"]],
		)
		self.assertEqual(stored, original + 10)
		first.fill(str(original))
		page.keyboard.press("Tab")
		page.wait_for_load_state("networkidle")
		page.wait_for_timeout(1500)
		self.assertEqual(self.errors, [])

	# ---- read-only states and roles ----

	def test_accountant_reads_the_shift_but_cannot_enter(self) -> None:
		page = self.login("accountant")
		self.go(page, "shift-entry?view=meters")
		self.assertFalse(self.screen(page, "data.shift.editable"))
		self.assertEqual(page.locator(ENTRY_INPUTS).count(), 0)
		self.assertIn("can read this shift", page.locator(".page-container:visible").inner_text())
		self.assertEqual(page.locator(".page-container:visible .primary-action:visible").count(), 0)

	def test_assistant_station_manager_can_enter_on_the_pages(self) -> None:
		page = self.login("assistant")
		self.go(page, "shift-entry?view=meters")
		self.assertTrue(self.screen(page, "data.shift.editable"))
		self.assertGreater(
			page.locator(".page-container:visible input[data-fieldname=closing_elec_cash]").count(), 0
		)
		self.go(page, "forecourt-overview")
		headings = page.locator(".page-container:visible .fc-section h5").all_inner_texts()
		self.assertIn("Before You Can Close", headings)
		self.assertEqual(self.errors, [])

	@unittest.skipUnless(CLOSED_SHIFT, "FMS_UI_CLOSED_SHIFT is not set")
	def test_closed_shift_is_read_only_on_every_screen(self) -> None:
		page = self.login()
		self.go(page, "forecourt-overview")
		# The chosen shift is kept while moving between screens in the same browser tab.
		page.evaluate(f"{SCREEN}.shift_field.field.set_value('{CLOSED_SHIFT}')")
		page.wait_for_load_state("networkidle")
		page.wait_for_timeout(1000)
		for view in ("meters", "dips", "cash-count", "mobile-money"):
			with self.subTest(view=view):
				page.locator(".body-sidebar .item-anchor", has_text=VIEWS[view]).first.click()
				page.wait_for_load_state("networkidle")
				page.wait_for_timeout(1000)
				self.assertEqual(self.screen(page, "doc.name"), CLOSED_SHIFT)
				self.assertEqual(page.locator(ENTRY_INPUTS).count(), 0)
				self.assertIn("Read-only", page.locator(".page-container:visible").inner_text())
		self.go(page, f"forecourt-shift/{CLOSED_SHIFT}")
		self.assertEqual(page.evaluate("Object.keys(cur_frm.custom_buttons)").count("Reconcile"), 0)

	def test_station_isolation(self) -> None:
		page = self.login()
		self.go(page, "forecourt-overview")
		shifts = self.screen(page, "data.shifts.map(s => s.name)")
		self.assertTrue(all(STATION in name for name in shifts))
		status, _ = self.call(
			page, "forecourt.api.shift_workspace.get_shift_workspace", station=OTHER_STATION
		)
		self.assertEqual(status, 403)
		status, reply = self.call(
			page,
			"frappe.client.get_list",
			doctype="Forecourt Shift",
			filters={"station": OTHER_STATION},
			fields=["name"],
		)
		self.assertEqual((status, reply["message"]), (200, []))

	# ---- form and list ----

	def test_list_shows_shift_status_and_new_shift_opens_the_create_dialog(self) -> None:
		page = self.login()
		self.go(page, f"forecourt-shift?station={STATION}")
		page.wait_for_selector(".list-row .es-badge__label", timeout=15000)
		indicators = page.locator(".list-row .es-badge__label").all_inner_texts()
		self.assertTrue(indicators)
		self.assertNotIn("Not Required", indicators)
		page.evaluate("frappe.listview_settings['Forecourt Shift'].primary_action()")
		page.wait_for_function("window.cur_dialog && cur_dialog.display")
		fields = page.evaluate("cur_dialog.fields.map(f => f.fieldname).filter(f => !f.startsWith('__'))")
		self.assertEqual(fields, ["station", "shift_template", "shift_date"])

	def test_form_has_the_ten_tabs_and_entry_actions(self) -> None:
		page = self.login()
		self.go(page, "forecourt-overview")
		name = self.screen(page, "doc.name")
		self.go(page, f"forecourt-shift/{name}")
		tabs = page.evaluate("cur_frm.layout.tabs.map(t => t.label)")
		self.assertEqual(
			tabs,
			[
				"Overview",
				"Meters",
				"Tank Dips",
				"Cashiers",
				"Collections",
				"Credit Sales",
				"Expenses & Own Use",
				"Resolutions",
				"Approvals",
				"Accounting",
			],
		)
		buttons = page.evaluate("Object.keys(cur_frm.custom_buttons)")
		for label in ("Reconcile", "Abandon Draft", "Fuel Delivery", "Spot Dip", "Incident"):
			self.assertIn(label, buttons)
		self.assertEqual(self.errors, [])

	# ---- layouts ----

	def test_tablet_and_phone_layouts(self) -> None:
		for viewport in ("tablet", "phone"):
			page = self.login(viewport=viewport)
			for route in ("forecourt-overview", "shift-entry?view=meters", "shift-entry?view=dips"):
				with self.subTest(viewport=viewport, route=route):
					self.go(page, route)
					self.no_sideways_scroll(page)
			if viewport == "phone":
				self.go(page, "shift-entry?view=meters")
				self.assertEqual(page.locator(".page-container:visible table").count(), 0)
				self.assertGreater(page.locator(".page-container:visible .frappe-card[data-row]").count(), 0)
		self.assertEqual(self.errors, [])


if __name__ == "__main__":
	unittest.main()

"""Desk UI tests for the Overview, Operations and Sales & Cash pages.

These drive a real browser against a running site, so they are NOT part of
`bench run-tests` (unit and integration). They skip themselves unless configured.

Run against the test site:

	bench --site test_fms serve --port 8011
	FMS_UI_PASSWORD=... python -m unittest discover -s apps/forecourt/ui_tests -v

Environment:
	FMS_UI_URL        base URL (default http://localhost:8011)
	FMS_UI_USER       login (default Administrator)
	FMS_UI_PASSWORD   password (required, never stored in the repository)
	FMS_UI_STATION    station code with an open shift (default KE-NBO-BRAVO)
	FMS_UI_WRITE      set to 1 to also run the test that creates a service invoice

Needs the `playwright` Python package and a Chromium it can launch.
"""

from __future__ import annotations

import os
import unittest

try:
	from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover
	sync_playwright = None

BASE = os.environ.get("FMS_UI_URL", "http://localhost:8011")
USER = os.environ.get("FMS_UI_USER", "Administrator")
PASSWORD = os.environ.get("FMS_UI_PASSWORD")
STATION = os.environ.get("FMS_UI_STATION", "KE-NBO-BRAVO")
WRITE = os.environ.get("FMS_UI_WRITE") == "1"

PAGES = {
	"overview": ("forecourt-overview", ["Current shift", "Fuel loss this month"]),
	"operations": (
		"station-operations",
		[
			"Meter Readings",
			"Dip Entries",
			"Tank Reconciliation",
			"Deliveries",
			"Own Use",
			"Expenses",
			"Incidents",
		],
	),
	"sales-cash": (
		"forecourt-sales-cash",
		[
			"Sales Summary",
			"Service Invoices",
			"Collections",
			"Receipts & Floats",
			"Payments & Expenses",
			"Cashier Reconciliation",
		],
	),
}
VIEWPORTS = {"desktop": (1440, 900), "tablet-landscape": (1024, 768), "tablet-portrait": (820, 1180)}

# Console noise that is not a page defect.
IGNORED = ("socket", "404", "favicon", "Failed to load resource")


@unittest.skipIf(sync_playwright is None, "playwright is not installed")
@unittest.skipIf(not PASSWORD, "FMS_UI_PASSWORD is not set")
class DeskPageTests(unittest.TestCase):
	@classmethod
	def setUpClass(cls) -> None:
		cls.pw = sync_playwright().start()
		cls.browser = cls.pw.chromium.launch()

	@classmethod
	def tearDownClass(cls) -> None:
		cls.browser.close()
		cls.pw.stop()

	def open(self, route: str, viewport: str = "desktop", station: str | None = STATION):
		width, height = VIEWPORTS[viewport]
		ctx = self.browser.new_context(viewport={"width": width, "height": height})
		self.addCleanup(ctx.close)
		reply = ctx.request.post(f"{BASE}/api/method/login", data={"usr": USER, "pwd": PASSWORD})
		self.assertTrue(reply.ok, "login failed")
		page = ctx.new_page()
		self.errors: list[str] = []
		page.on("pageerror", lambda e: self.errors.append(str(e)))
		page.on(
			"console",
			lambda m: m.type == "error"
			and not any(s in m.text for s in IGNORED)
			and self.errors.append(m.text),
		)
		page.goto(f"{BASE}/desk/{route}")
		page.wait_for_selector(".layout-main .frappe-card, .layout-main .text-muted", timeout=20000)
		if station and page.locator("select[data-fieldname=station]").count():
			page.select_option("select[data-fieldname=station]", station)
		page.wait_for_load_state("networkidle")
		return page

	def test_pages_render_their_sections_without_console_errors(self) -> None:
		for name, (route, headings) in PAGES.items():
			with self.subTest(page=name):
				page = self.open(route)
				shown = [t.strip() for t in page.locator(".fc-section h5").all_inner_texts()]
				for heading in headings:
					self.assertTrue(
						any(heading in s for s in shown), f"{name}: section {heading!r} missing, saw {shown}"
					)
				self.assertEqual(self.errors, [])

	def test_no_page_level_horizontal_scroll_and_wide_tables_scroll_inside(self) -> None:
		for viewport in VIEWPORTS:
			for name, (route, _headings) in PAGES.items():
				with self.subTest(viewport=viewport, page=name):
					page = self.open(route, viewport)
					width = page.evaluate("document.documentElement.scrollWidth")
					self.assertLessEqual(width, page.viewport_size["width"], "page scrolls sideways")
					wrappers = page.evaluate(
						"""() => [...document.querySelectorAll('.layout-main table')].map(t => {
							const w = t.closest('.table-responsive');
							return w ? getComputedStyle(w).overflowX : null;
						})"""
					)
					self.assertTrue(
						all(o == "auto" for o in wrappers), f"table outside a scroll wrapper: {wrappers}"
					)

	def test_sidebar_links_navigate_between_the_three_pages(self) -> None:
		page = self.open("forecourt-overview", station=None)
		sidebar = page.locator(".body-sidebar")
		self.assertTrue(sidebar.is_visible())
		for label, route in (
			("Operations", "station-operations"),
			("Sales & Cash", "forecourt-sales-cash"),
			("Overview", "forecourt-overview"),
		):
			sidebar.get_by_text(label, exact=True).first.click()
			page.wait_for_url(f"**/desk/{route}")
		self.assertEqual(self.errors, [])

	def test_operations_creation_buttons_open_the_native_forms(self) -> None:
		page = self.open("station-operations")
		for button, doctype in (
			("new-grn", "purchase-receipt"),
			("new-own-use", "stock-entry"),
			("new-incident", "forecourt-incident"),
		):
			with self.subTest(button=button):
				page.locator(f"[data-act='{button}']").first.click()
				page.wait_for_url(f"**/desk/{doctype}/new*", timeout=15000)
				page.go_back()
				page.wait_for_selector(".fc-section")

	@unittest.skipUnless(WRITE, "FMS_UI_WRITE=1 creates a service invoice")
	def test_service_invoice_dialog_creates_an_invoice_and_updates_the_page(self) -> None:
		page = self.open("forecourt-sales-cash")
		before = page.locator(".fc-section:has(h5:text('Service Invoices')) tbody tr").count()
		page.locator("[data-act=service-invoice]").click()
		page.wait_for_selector(".modal.show")
		page.evaluate(
			"""() => {
				const d = cur_dialog, f = d.fields_dict.lines;
				f.df.data = [{item_code: 'Consulting', qty: 1, rate: 100}];
				f.grid.df.data = f.df.data;
				f.grid.refresh();
				d.set_value('driver', 'UI Test Driver');
			}"""
		)
		page.get_by_role("button", name="Create").last.click()
		page.wait_for_selector(".modal.show", state="detached", timeout=20000)
		page.wait_for_load_state("networkidle")
		after = page.locator(".fc-section:has(h5:text('Service Invoices')) tbody tr").count()
		self.assertEqual(after, before + 1)
		self.assertEqual(self.errors, [])


if __name__ == "__main__":
	unittest.main()

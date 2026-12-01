import unittest
from datetime import date, timedelta
from unittest.mock import patch

from bs4 import BeautifulSoup

from app import create_app
from app.services.users import User, UserService
from tests.tests_helpers import sign_in


class PantryExpirationWebTests(unittest.TestCase):
    def setUp(self):
        self.user = User("test-user", "Test User", "test@example.com", "unused-hash")
        self.client = create_app(users=UserService([self.user])).test_client()
        sign_in(self.client)

        self.today = date(2026, 11, 29)
        clock = self.enterContext(patch("app.web.inventory.date", wraps=date))
        self.today_mock = clock.today
        self.today_mock.return_value = self.today

    def add_item(self, name, expiration_date="", quantity="1", unit="cups"):
        return self.client.post("/pantry", data={
            "name": name,
            "quantity": quantity,
            "unit": unit,
            "expiration_date": expiration_date,
        })

    def pantry_page(self):
        response = self.client.get("/pantry")
        self.assertEqual(response.status_code, 200)
        return BeautifulSoup(response.data, "html.parser")

    def test_warns_from_three_days_out_through_expiration_day(self):
        cases = (
            ("Oats", None, None, False),
            ("Lettuce", 4, "Expires on", False),
            ("Spinach", 3, "Expiring soon", True),
            ("Mushrooms", 2, "Expiring soon", True),
            ("Cream", 1, "Expiring soon", True),
            ("Milk", 0, "Expiring soon", True),
            ("Yogurt", -1, "Expired on", True),
        )
        for name, days, _, _ in cases:
            expiration_date = "" if days is None else (self.today + timedelta(days=days)).isoformat()
            self.assertEqual(self.add_item(name, expiration_date).status_code, 302)

        page = self.pantry_page()
        date_input = page.select_one('input[name="expiration_date"][type="date"]')
        self.assertIsNotNone(date_input)
        self.assertFalse(date_input.has_attr("required"))
        rows = page.select(".pantry-items li")
        self.assertEqual(len(rows), len(cases))
        for row, (name, days, message, warning) in zip(rows, cases):
            with self.subTest(ingredient=name):
                self.assertIn(name, row.get_text())
                self.assertEqual(row.select_one(".pantry-expiration-warning") is not None, warning)
                if days is None:
                    self.assertIsNone(row.select_one("time"))
                else:
                    self.assertIn(message, row.get_text())
                    expected_date = self.today + timedelta(days=days)
                    self.assertEqual(row.select_one("time")["datetime"], expected_date.isoformat())

    def test_warning_updates_on_a_later_visit(self):
        expiration_date = self.today + timedelta(days=4)
        self.add_item("Spinach", expiration_date.isoformat())
        self.assertIsNone(self.pantry_page().select_one(".pantry-expiration-warning"))

        self.today_mock.return_value = self.today + timedelta(days=1)
        warning = self.pantry_page().select_one(".pantry-expiration-warning")
        self.assertIn("Expiring soon", warning.get_text())

    def test_ingredient_quantities_merge_only_when_expiration_dates_match(self):
        soon = self.today + timedelta(days=3)
        later = self.today + timedelta(days=6)
        self.add_item("Milk", soon.isoformat(), "1")
        self.add_item("milk", soon.isoformat(), "2", "CUPS")
        self.add_item("Milk", later.isoformat(), "4")
        self.add_item("Milk", quantity="5")

        self.assertEqual(
            [(item.quantity, item.expiration_date) for item in self.user.pantry],
            [(3, soon), (4, later), (5, None)],
        )
        warnings = self.pantry_page().select(".pantry-expiration-warning")
        self.assertEqual(len(warnings), 1)
        self.assertIn("3.0 cups Milk", warnings[0].parent.get_text())

    def test_invalid_expiration_date_does_not_add_an_item(self):
        response = self.add_item("Milk", "2026-02-30")

        self.assertIn(b"Enter a valid expiration date", response.data)
        self.assertEqual(self.user.pantry, [])

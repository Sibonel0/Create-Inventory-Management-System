import tempfile
import unittest

from pathlib import Path

from app import create_app, models


class InventoryAlertTests(unittest.TestCase):

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "alerts-test-secret",
            "DATABASE": str(Path(self.directory.name) / "inventory.db")
        })
        self.client = self.app.test_client()

    def add_product(self, name, category, stock):
        with self.app.app_context():
            return models.add_product(
                name,
                category,
                12.0,
                stock
            )

    def test_alert_page_shows_only_low_stock_products(self):
        self.add_product("Nearly empty", "Office", 2)
        self.add_product("Well stocked", "Office", 12)

        response = self.client.get("/alerts")

        self.assertEqual(response.status_code, 200)
        alert_panel = response.data.split(
            b"<h2>Low-stock alerts</h2>", 1
        )[1].split(b"</section>", 1)[0]
        self.assertIn(b"Nearly empty", alert_panel)
        self.assertNotIn(b"Well stocked", alert_panel)

    def test_search_filters_by_category(self):
        self.add_product("Desk", "Furniture", 4)
        self.add_product("Notebook", "Stationery", 20)

        response = self.client.get("/search?category=Furniture")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Desk", response.data)
        self.assertNotIn(b"Notebook", response.data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
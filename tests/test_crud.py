import re
import tempfile
import unittest

from pathlib import Path

from app import create_app, models


class InventoryCrudTests(unittest.TestCase):

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "crud-test-secret",
            "DATABASE": str(Path(self.directory.name) / "inventory.db")
        })
        self.client = self.app.test_client()

    def csrf_token(self):
        response = self.client.get("/add")
        self.assertEqual(response.status_code, 200)
        match = re.search(
            r'name="csrf_token"\s+value="([^"]+)"',
            response.get_data(as_text=True)
        )
        self.assertIsNotNone(match)
        return match.group(1)

    def post(self, path, data=None):
        payload = dict(data or {})
        payload["csrf_token"] = self.csrf_token()
        return self.client.post(path, data=payload)

    def product(self, stock=8):
        response = self.post("/add", {
            "name": "Desk lamp",
            "category": "Lighting",
            "price": "24.50",
            "initial_stock": str(stock)
        })
        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            return models.get_products()[0]

    def test_create_update_and_archive_product(self):
        product = self.product()
        product_id = product["id"]

        response = self.post(f"/edit/{product_id}", {
            "name": "LED desk lamp",
            "category": "Lighting",
            "price": "29.99"
        })
        self.assertEqual(response.status_code, 302)

        with self.app.app_context():
            updated = models.get_product_by_id(product_id)
            self.assertEqual(updated["name"], "LED desk lamp")
            self.assertEqual(updated["price"], 29.99)
            self.assertEqual(updated["initial_stock"], 8)

        response = self.post(f"/delete/{product_id}")
        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            self.assertIsNone(models.get_product_by_id(product_id))

    def test_stock_movement_updates_inventory(self):
        product = self.product(stock=4)
        response = self.post("/stock", {
            "product_id": str(product["id"]),
            "movement_type": "in",
            "quantity": "3"
        })
        self.assertEqual(response.status_code, 302)

        with self.app.app_context():
            current = models.get_product_by_id(product["id"])
            self.assertEqual(current["current_stock"], 7)


if __name__ == "__main__":
    unittest.main(verbosity=2)
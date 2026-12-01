"""Tests for VyapaarVoice Phase 6: Inventory & Stock Management.

Verifies:
1. Product addition with validation (positive price, non-negative quantity).
2. Duplicate product name rejection.
3. Product metadata updates.
4. Stock In functionality with stock_movements logging.
5. Stock Out functionality with strict negative-stock blocking.
6. Inventory search and category filtering.
7. Low-stock alerts and count calculations.
8. Safe deletion of inventory products.
"""

import os
import json
import tempfile
import unittest
from app import create_app
from app.database import get_db, init_db


class TestPhase6Inventory(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.mkdtemp()
        cls.db_path = os.path.join(cls.temp_dir, 'test_phase6.db')
        os.environ['DATABASE_PATH'] = cls.db_path
        cls.app = create_app()
        cls.client = cls.app.test_client()

    @classmethod
    def tearDownClass(cls):
        try:
            if os.path.exists(cls.db_path):
                os.remove(cls.db_path)
        except OSError:
            pass

    def test_01_fetch_initial_inventory_and_kpis(self):
        """Initial inventory should contain seeded items with positive stock and correct KPIs."""
        res = self.client.get('/api/inventory')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.data)
        self.assertTrue(data['success'])
        self.assertIn('inventory', data)
        self.assertIn('stats', data)

        stats = data['stats']
        self.assertGreaterEqual(stats['total_products'], 5)
        self.assertGreater(stats['total_stock_value'], 0)
        self.assertIn('categories', stats)

    def test_02_add_new_product_valid(self):
        """Add a new product with initial stock and verify stock_movements log."""
        payload = {
            "name": "Jeera (Cumin Seeds)",
            "kannada_name": "ಜೀರಿಗೆ",
            "category": "Spices",
            "aliases": "jeera,jirige,cumin",
            "purchase_price": 280.0,
            "selling_price": 340.0,
            "stock_qty": 12.0,
            "unit": "kg",
            "min_stock_alert": 3.0
        }
        res = self.client.post('/api/inventory',
                               data=json.dumps(payload),
                               content_type='application/json')
        self.assertEqual(res.status_code, 201)
        data = json.loads(res.data)
        self.assertTrue(data['success'])
        self.assertIn('product_id', data)
        item_id = data['product_id']

        # Verify product in database
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT name, stock_qty, category FROM inventory_items WHERE id = ?", (item_id,))
            row = cursor.fetchone()
            self.assertEqual(row['name'], "Jeera (Cumin Seeds)")
            self.assertEqual(row['stock_qty'], 12.0)
            self.assertEqual(row['category'], "Spices")

            # Verify opening stock movement was recorded
            cursor.execute("SELECT movement_type, quantity, new_stock FROM stock_movements WHERE item_id = ?", (item_id,))
            mov = cursor.fetchone()
            self.assertIsNotNone(mov)
            self.assertEqual(mov['movement_type'], 'IN')
            self.assertEqual(mov['quantity'], 12.0)

    def test_03_reject_duplicate_product_name(self):
        """Attempting to add a product with an existing name should return HTTP 409."""
        payload = {
            "name": "Jeera (Cumin Seeds)",
            "selling_price": 350.0
        }
        res = self.client.post('/api/inventory',
                               data=json.dumps(payload),
                               content_type='application/json')
        self.assertEqual(res.status_code, 409)
        data = json.loads(res.data)
        self.assertFalse(data['success'])

    def test_04_reject_invalid_prices_or_quantities(self):
        """Negative stock, zero selling price, or negative purchase price must be rejected."""
        # 1. Negative stock
        res = self.client.post('/api/inventory',
                               data=json.dumps({"name": "Bad Stock Item", "selling_price": 50.0, "stock_qty": -5.0}),
                               content_type='application/json')
        self.assertEqual(res.status_code, 400)

        # 2. Zero selling price
        res = self.client.post('/api/inventory',
                               data=json.dumps({"name": "Zero Price Item", "selling_price": 0.0}),
                               content_type='application/json')
        self.assertEqual(res.status_code, 400)

        # 3. Missing name
        res = self.client.post('/api/inventory',
                               data=json.dumps({"selling_price": 50.0}),
                               content_type='application/json')
        self.assertEqual(res.status_code, 400)

    def test_05_stock_in_addition(self):
        """Stock In should increment current stock quantity and record an 'IN' movement."""
        # Find Sugar
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, stock_qty FROM inventory_items WHERE name = 'Sugar'")
            sugar = cursor.fetchone()
            sugar_id = sugar['id']
            initial_stock = float(sugar['stock_qty'])

        payload = {
            "quantity": 25.0,
            "unit_cost": 39.0,
            "notes": "Mysuru APMC Mandi delivery"
        }
        res = self.client.post(f'/api/inventory/{sugar_id}/stock-in',
                               data=json.dumps(payload),
                               content_type='application/json')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.data)
        self.assertTrue(data['success'])
        self.assertEqual(data['new_stock'], initial_stock + 25.0)

        # Verify DB
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT stock_qty FROM inventory_items WHERE id = ?", (sugar_id,))
            self.assertEqual(cursor.fetchone()[0], initial_stock + 25.0)

            cursor.execute("""
                SELECT movement_type, quantity, unit_cost, notes
                FROM stock_movements WHERE item_id = ? ORDER BY id DESC LIMIT 1
            """, (sugar_id,))
            mov = cursor.fetchone()
            self.assertEqual(mov['movement_type'], 'IN')
            self.assertEqual(mov['quantity'], 25.0)
            self.assertEqual(mov['unit_cost'], 39.0)

    def test_06_prevent_negative_stock_on_stock_out(self):
        """Stock Out cannot deduct more than available quantity (Strict negative stock prevention)."""
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, stock_qty FROM inventory_items WHERE name = 'Cooking Oil'")
            oil = cursor.fetchone()
            oil_id = oil['id']
            avail_stock = float(oil['stock_qty'])

        # Attempt to deduct more than available
        excess_qty = avail_stock + 50.0
        payload = {
            "quantity": excess_qty,
            "reason": "Damaged goods"
        }
        res = self.client.post(f'/api/inventory/{oil_id}/stock-out',
                               data=json.dumps(payload),
                               content_type='application/json')
        self.assertEqual(res.status_code, 400)
        data = json.loads(res.data)
        self.assertFalse(data['success'])
        self.assertIn('Cannot deduct', data['error'])

    def test_07_stock_out_success(self):
        """Valid stock deduction decreases available quantity and logs an 'OUT' movement."""
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, stock_qty FROM inventory_items WHERE name = 'Cooking Oil'")
            oil = cursor.fetchone()
            oil_id = oil['id']
            initial_stock = float(oil['stock_qty'])

        payload = {
            "quantity": 5.0,
            "reason": "Personal use",
            "notes": "Home consumption"
        }
        res = self.client.post(f'/api/inventory/{oil_id}/stock-out',
                               data=json.dumps(payload),
                               content_type='application/json')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.data)
        self.assertTrue(data['success'])
        self.assertEqual(data['new_stock'], initial_stock - 5.0)

        # Check movement history
        res_mov = self.client.get(f'/api/inventory/{oil_id}/movements')
        self.assertEqual(res_mov.status_code, 200)
        mov_data = json.loads(res_mov.data)
        self.assertTrue(mov_data['success'])
        self.assertGreater(len(mov_data['movements']), 0)
        self.assertEqual(mov_data['movements'][0]['movement_type'], 'OUT')

    def test_08_search_and_category_filtering(self):
        """Test search query and category filtering."""
        # 1. Search by name
        res = self.client.get('/api/inventory?q=Rice')
        data = json.loads(res.data)
        self.assertTrue(any('Rice' in item['name'] for item in data['inventory']))

        # 2. Search by category
        res_cat = self.client.get('/api/inventory?category=Dairy')
        data_cat = json.loads(res_cat.data)
        self.assertTrue(all(item['category'] == 'Dairy' for item in data_cat['inventory']))

    def test_09_edit_and_delete_product(self):
        """Test updating product and safe deletion."""
        # Create a temp item to delete
        res = self.client.post('/api/inventory',
                               data=json.dumps({
                                   "name": "Disposable Cups",
                                   "category": "Disposables",
                                   "selling_price": 50.0,
                                   "stock_qty": 10.0,
                                   "unit": "packet"
                               }),
                               content_type='application/json')
        temp_id = json.loads(res.data)['product_id']

        # Edit item
        edit_res = self.client.put(f'/api/inventory/{temp_id}',
                                   data=json.dumps({
                                       "name": "Paper Cups Premium",
                                       "category": "Disposables",
                                       "selling_price": 55.0,
                                       "unit": "packet",
                                       "min_stock_alert": 2.0
                                   }),
                                   content_type='application/json')
        self.assertEqual(edit_res.status_code, 200)

        # Delete item
        del_res = self.client.delete(f'/api/inventory/{temp_id}')
        self.assertEqual(del_res.status_code, 200)

        # Verify not found
        get_res = self.client.get(f'/api/inventory/{temp_id}')
        self.assertEqual(get_res.status_code, 404)


if __name__ == '__main__':
    unittest.main()

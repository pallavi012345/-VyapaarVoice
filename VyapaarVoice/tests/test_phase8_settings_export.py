"""Tests for VyapaarVoice Phase 8: Settings and Data Export.

Verifies:
1. Shop profile and voice preferences retrieval (GET /api/settings).
2. Updating shop profile and preferences in SQLite (POST /api/settings).
3. Exporting transactions to CSV (GET /api/export/transactions).
4. Exporting customers and Udhari balances to CSV (GET /api/export/customers).
5. Exporting inventory catalog to CSV (GET /api/export/products).
6. Resetting demo data with 'RESET' confirmation safety check.
7. Rejection of reset data without explicit 'RESET' confirmation.
8. Demo session exit endpoint (POST /api/settings/logout).
"""

import os
import json
import tempfile
import unittest
from app import create_app
from app.database import get_db


class TestPhase8SettingsExport(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.mkdtemp()
        cls.db_path = os.path.join(cls.temp_dir, 'test_phase8.db')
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

    def test_01_get_settings_defaults(self):
        """Settings endpoint returns seeded defaults for Shree Lakshmi Provision Store."""
        res = self.client.get('/api/settings')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.data)
        self.assertTrue(data['success'])
        settings = data['settings']
        self.assertEqual(settings.get('shop_name'), "Shree Lakshmi Provision Store")
        self.assertIn('language', settings)
        self.assertIn('voice_rate', settings)

    def test_02_update_settings(self):
        """Updating shop profile and preferences persists in SQLite."""
        payload = {
            "shop_name": "Shree Lakshmi Super Kirana",
            "owner_name": "Mithun C.",
            "phone": "9999888877",
            "language": "kn-IN",
            "voice_rate": "1.15"
        }
        res = self.client.post('/api/settings',
                               data=json.dumps(payload),
                               content_type='application/json')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.data)
        self.assertTrue(data['success'])

        # Verify persisted in database
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT value FROM shop_settings WHERE key = 'shop_name'")
            self.assertEqual(cursor.fetchone()[0], "Shree Lakshmi Super Kirana")
            cursor.execute("SELECT value FROM shop_settings WHERE key = 'voice_rate'")
            self.assertEqual(cursor.fetchone()[0], "1.15")

    def test_03_export_transactions_csv(self):
        """Transactions export should return a valid CSV file with correct headers."""
        res = self.client.get('/api/export/transactions')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.mimetype, 'text/csv')
        self.assertIn('vyapaarvoice_transactions_', res.headers['Content-Disposition'])

        csv_text = res.data.decode('utf-8')
        lines = csv_text.strip().split('\r\n')
        if len(lines) == 1:
            lines = csv_text.strip().split('\n')

        header = lines[0]
        self.assertIn('Transaction ID', header)
        self.assertIn('Type', header)
        self.assertIn('Amount (INR)', header)
        self.assertGreaterEqual(len(lines), 2)  # Header + at least 1 seed transaction

    def test_04_export_customers_csv(self):
        """Customers export should return a CSV with customer balances."""
        res = self.client.get('/api/export/customers')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.mimetype, 'text/csv')
        self.assertIn('vyapaarvoice_customers_', res.headers['Content-Disposition'])

        csv_text = res.data.decode('utf-8')
        self.assertIn('Customer Name', csv_text)
        self.assertIn('Outstanding Balance (INR)', csv_text)
        self.assertIn('Ramesh', csv_text)

    def test_05_export_products_csv(self):
        """Inventory export should return a CSV with stock quantities and valuations."""
        res = self.client.get('/api/export/products')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.mimetype, 'text/csv')
        self.assertIn('vyapaarvoice_inventory_', res.headers['Content-Disposition'])

        csv_text = res.data.decode('utf-8')
        self.assertIn('Product Name', csv_text)
        self.assertIn('Available Stock', csv_text)
        self.assertIn('Selling Price (INR)', csv_text)

    def test_06_reset_data_protection(self):
        """Resetting data without 'RESET' confirmation must be blocked."""
        res = self.client.post('/api/settings/reset-data',
                               data=json.dumps({"confirmation": "yes"}),
                               content_type='application/json')
        self.assertEqual(res.status_code, 400)
        data = json.loads(res.data)
        self.assertFalse(data['success'])
        self.assertIn("Confirmation code 'RESET' is required", data['error'])

    def test_07_reset_data_with_confirmation(self):
        """Resetting data with 'RESET' confirmation restores clean baseline."""
        res = self.client.post('/api/settings/reset-data',
                               data=json.dumps({"confirmation": "RESET"}),
                               content_type='application/json')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.data)
        self.assertTrue(data['success'])

        # Verify audit log recorded the reset
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT action FROM audit_logs WHERE action = 'RESET_DATA'")
            self.assertIsNotNone(cursor.fetchone())

    def test_08_logout_endpoint(self):
        """Logout endpoint returns success."""
        res = self.client.post('/api/settings/logout')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.data)
        self.assertTrue(data['success'])


if __name__ == '__main__':
    unittest.main()

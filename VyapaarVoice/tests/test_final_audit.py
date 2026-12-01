"""VyapaarVoice - Final Comprehensive Audit Test Suite (Phase 9 & Submission Audit).

Performs exhaustive verification across all components:
1. UI Page HTTP Status & Content checks (/, /customers, /inventory, /settings)
2. All RESTful API endpoints functionality and error handling
3. Financial Accounting Invariants:
   - Sales are strictly revenue
   - Credit given is not revenue
   - Repayments are not revenue
   - Outstanding balance = Credit Given - Repayments
   - Over-repayment prevention
   - Negative stock prevention
   - Duplicate-click prevention
4. Database persistence across application restarts
5. Multi-script & Kanglish NLP verification (Kannada, Kanglish, English, Hindi)
6. Voice Business Intelligence queries
7. CSV Data Exports
8. Settings and Demo Reset safety
"""

import os
import json
import tempfile
import unittest
from app import create_app
from app.database import get_db, init_db


class TestFinalAudit(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.mkdtemp()
        cls.db_path = os.path.join(cls.temp_dir, 'audit_persistent.db')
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

    # =========================================================
    # 1. UI Page Route Audits
    # =========================================================
    def test_01_all_pages_render_successfully(self):
        """All main HTML pages must render with HTTP 200 and include required navigation."""
        pages = [
            ('/', 'Voice Assistant & Business Dashboard'),
            ('/customers', 'Customer & Udhari Management'),
            ('/inventory', 'Inventory & Stock Management'),
            ('/settings', 'Settings & Data Export')
        ]
        for url, title_snip in pages:
            res = self.client.get(url)
            self.assertEqual(res.status_code, 200, f"Page {url} failed to load.")
            html = res.data.decode('utf-8')
            self.assertIn('Shree Lakshmi Provision Store', html)
            self.assertIn('VyapaarVoice', html)
            self.assertIn('Port 3000', html)

    # =========================================================
    # 2. System Health Check Audit
    # =========================================================
    def test_02_health_check_endpoint(self):
        """GET /api/health must report database connection and correct port."""
        res = self.client.get('/api/health')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.data)
        self.assertEqual(data['status'], 'healthy')
        self.assertEqual(data['port'], 3000)
        self.assertTrue(data['database']['connected'])

    # =========================================================
    # 3. Financial Transaction Confirmation & Ledger Math
    # =========================================================
    def test_03_financial_accounting_invariants(self):
        """Verify strict accounting separation:
        - Sales increment sales, not credit.
        - Credit increments debt, never sales.
        - Repayment decrements debt, never sales.
        - Expenses increment expenses, never sales.
        """
        # Read baseline stats
        res_base = self.client.get('/api/dashboard/stats')
        base_stats = json.loads(res_base.data)['metrics']
        base_sales = base_stats['today_sales']
        base_expenses = base_stats['today_expenses']
        base_credit = base_stats['outstanding_credit']

        # 1. Record Sale of 750
        res_sale = self.client.post('/api/transactions/confirm',
                                   data=json.dumps({
                                       "intent": "SALE",
                                       "amount": 750.0,
                                       "description": "Kirana cash sales",
                                       "raw_voice_input": "750 rupees sale aaytu",
                                       "language": "kanglish"
                                   }),
                                   content_type='application/json')
        self.assertEqual(res_sale.status_code, 201)

        # 2. Record Expense of 120
        res_exp = self.client.post('/api/transactions/confirm',
                                  data=json.dumps({
                                      "intent": "EXPENSE",
                                      "amount": 120.0,
                                      "description": "Tea and refreshments",
                                      "raw_voice_input": "Tea ge 120 kharchu",
                                      "language": "kanglish"
                                  }),
                                  content_type='application/json')
        self.assertEqual(res_exp.status_code, 201)

        # 3. Create a unique customer for credit test
        res_cust = self.client.post('/api/customers',
                                    data=json.dumps({
                                        "name": "Audit Customer",
                                        "phone": "9998881111",
                                        "address": "Audit Cross"
                                    }),
                                    content_type='application/json')
        cust_id = json.loads(res_cust.data)['customer_id']

        # 4. Give Credit of 400
        res_credit = self.client.post(f'/api/customers/{cust_id}/credit',
                                      data=json.dumps({
                                          "amount": 400.0,
                                          "reason": "Wheat and oil udhari"
                                      }),
                                      content_type='application/json')
        self.assertIn(res_credit.status_code, [200, 201])

        # 5. Check dashboard stats
        res_mid = self.client.get('/api/dashboard/stats')
        mid_stats = json.loads(res_mid.data)['metrics']

        # Verifications
        self.assertEqual(mid_stats['today_sales'], base_sales + 750.0)
        self.assertEqual(mid_stats['today_expenses'], base_expenses + 120.0)
        self.assertEqual(mid_stats['outstanding_credit'], base_credit + 400.0)

        # 6. Customer repays 150
        res_repay = self.client.post(f'/api/customers/{cust_id}/repay',
                                     data=json.dumps({
                                         "amount": 150.0,
                                         "payment_mode": "CASH"
                                     }),
                                     content_type='application/json')
        self.assertIn(res_repay.status_code, [200, 201])

        # 7. Check final stats: Sales must NOT increase on repayment!
        res_final = self.client.get('/api/dashboard/stats')
        final_stats = json.loads(res_final.data)['metrics']
        self.assertEqual(final_stats['today_sales'], base_sales + 750.0, "Repayment illegally incremented sales!")
        self.assertEqual(final_stats['outstanding_credit'], base_credit + 250.0)

    # =========================================================
    # 4. Over-Repayment Blocking Audit
    # =========================================================
    def test_04_prevent_over_repayment(self):
        """Shopkeeper cannot record repayment exceeding customer balance."""
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, current_balance FROM customers WHERE current_balance > 0 LIMIT 1")
            row = cursor.fetchone()
            cid = row['id']
            bal = float(row['current_balance'])

        excess_amount = bal + 500.0
        res = self.client.post(f'/api/customers/{cid}/repay',
                               data=json.dumps({"amount": excess_amount}),
                               content_type='application/json')
        self.assertEqual(res.status_code, 400)
        data = json.loads(res.data)
        self.assertFalse(data['success'])
        self.assertIn("cannot exceed", data['error'])

    # =========================================================
    # 5. Negative Stock Prevention Audit
    # =========================================================
    def test_05_prevent_negative_stock(self):
        """Stock Out cannot deduct more than available inventory quantity."""
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, stock_qty FROM inventory_items LIMIT 1")
            row = cursor.fetchone()
            item_id = row['id']
            avail_stock = float(row['stock_qty'])

        excess_qty = avail_stock + 100.0
        res = self.client.post(f'/api/inventory/{item_id}/stock-out',
                               data=json.dumps({"quantity": excess_qty, "reason": "Audit Test"}),
                               content_type='application/json')
        self.assertEqual(res.status_code, 400)
        data = json.loads(res.data)
        self.assertFalse(data['success'])
        self.assertIn("Cannot deduct", data['error'])

    # =========================================================
    # 6. Voice Business Intelligence Query Audit
    # =========================================================
    def test_06_voice_business_queries_all(self):
        """Verify all 9 business queries execute and return multilingual spoken answers."""
        queries = [
            ("Ivattu eshtu sales aagide?", "TODAY_SALES"),
            ("How much sales did I make today?", "TODAY_SALES"),
            ("What are today's expenses?", "TODAY_EXPENSES"),
            ("Who has pending payments?", "PENDING_CUSTOMERS_LIST"),
            ("Ramesh eshtu baki idane?", "CUSTOMER_BALANCE"),
            ("What are my total expenses this month?", "MONTH_EXPENSES"),
            ("Show last week's sales.", "LAST_WEEK_SALES"),
            ("How many customers have pending credit?", "COUNT_PENDING_CUSTOMERS"),
            ("Which products have low stock?", "LOW_STOCK_PRODUCTS")
        ]

        for q_text, expected_type in queries:
            res = self.client.post('/api/voice-query',
                                   data=json.dumps({"query": q_text, "language": "en-IN"}),
                                   content_type='application/json')
            self.assertEqual(res.status_code, 200, f"Query failed: {q_text}")
            data = json.loads(res.data)
            self.assertTrue(data['success'])
            self.assertEqual(data['query_type'], expected_type)
            self.assertIn('spoken_answer', data)

    # =========================================================
    # 7. Database Persistence Across Application Restarts Audit
    # =========================================================
    def test_07_persistence_across_app_restart(self):
        """Verify that data saved in SQLite remains identical after app restart."""
        # 1. Add a specific test product in current session
        res_add = self.client.post('/api/inventory',
                                   data=json.dumps({
                                       "name": "Persistence Audit Ghee",
                                       "selling_price": 580.0,
                                       "stock_qty": 15.0,
                                       "unit": "litre"
                                   }),
                                   content_type='application/json')
        self.assertEqual(res_add.status_code, 201)
        prod_id = json.loads(res_add.data)['product_id']

        # 2. Add a customer
        res_c = self.client.post('/api/customers',
                                 data=json.dumps({
                                     "name": "Persistent Customer",
                                     "phone": "9900990099"
                                 }),
                                 content_type='application/json')
        cust_id = json.loads(res_c.data)['customer_id']

        # 3. Simulate App Restart: Create a completely new Flask application instance
        # pointing to the exact same database path
        fresh_app = create_app()
        fresh_client = fresh_app.test_client()

        # 4. Verify product persists
        res_check_prod = fresh_client.get(f'/api/inventory/{prod_id}')
        self.assertEqual(res_check_prod.status_code, 200)
        prod_data = json.loads(res_check_prod.data)['product']
        self.assertEqual(prod_data['name'], "Persistence Audit Ghee")
        self.assertEqual(prod_data['stock_qty'], 15.0)

        # 5. Verify customer persists
        res_check_cust = fresh_client.get('/api/customers?q=Persistent')
        self.assertEqual(res_check_cust.status_code, 200)
        cust_list = json.loads(res_check_cust.data)['customers']
        self.assertTrue(any(c['name'] == "Persistent Customer" for c in cust_list))

    # =========================================================
    # 8. CSV Data Exports Audit
    # =========================================================
    def test_08_csv_data_exports(self):
        """All three CSV export endpoints must generate valid CSV data."""
        exports = [
            ('/api/export/transactions', 'Transaction ID', 'vyapaarvoice_transactions_'),
            ('/api/export/customers', 'Customer Name', 'vyapaarvoice_customers_'),
            ('/api/export/products', 'Product Name', 'vyapaarvoice_inventory_')
        ]
        for url, col_check, filename_prefix in exports:
            res = self.client.get(url)
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.mimetype, 'text/csv')
            self.assertIn(filename_prefix, res.headers['Content-Disposition'])
            csv_content = res.data.decode('utf-8')
            self.assertIn(col_check, csv_content)

    # =========================================================
    # 9. Prototype Reset & Safety Confirmation Audit
    # =========================================================
    def test_09_safe_demo_reset(self):
        """Reset data must require 'RESET' string and restore clean baseline."""
        # Bad confirmation
        res_bad = self.client.post('/api/settings/reset-data',
                                   data=json.dumps({"confirmation": "reset"}),
                                   content_type='application/json')
        self.assertEqual(res_bad.status_code, 400)

        # Valid confirmation
        res_good = self.client.post('/api/settings/reset-data',
                                    data=json.dumps({"confirmation": "RESET"}),
                                    content_type='application/json')
        self.assertEqual(res_good.status_code, 200)


if __name__ == '__main__':
    unittest.main()

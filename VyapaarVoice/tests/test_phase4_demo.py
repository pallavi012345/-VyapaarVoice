"""End-to-End Verification Test Suite for Phase 4 Core Demo Workflow.

Tests each step specified in Phase 4 Step 8:
1. Type '500 rupees sale' -> parse -> confirm -> saved as SALE
2. Type 'Tea expense 100 rupees' -> parse -> confirm -> saved as EXPENSE
3. Type 'Ramesh ge 500 rupees udhari kotte' -> parse -> confirm -> saved as CREDIT_GIVEN
4. Type 'Ramesh paid back 200 rupees' -> parse -> confirm -> saved as REPAYMENT
5. Ramesh's outstanding balance is exactly ₹300 after credit + repayment
6. Credit given does not increase sales total
7. Repayment does not increase sales total
8. Cancel does not save anything to database
9. Clicking confirm repeatedly does not create duplicate transactions
10. Database persistence retains all saved transactions
11. Dashboard totals update correctly with real SQLite data
12. Unclear amounts require clarification
13. Excessive repayment above outstanding balance is rejected
"""

import os
import unittest
import tempfile
import sqlite3

from app import create_app
from app.database import get_db, init_db


class TestPhase4CoreDemo(unittest.TestCase):
    """End-to-end integration tests for Phase 4."""

    @classmethod
    def setUpClass(cls):
        # Create a fresh isolated test database
        cls.temp_db_fd, cls.temp_db_path = tempfile.mkstemp(suffix='.db')
        os.environ['DATABASE_PATH'] = cls.temp_db_path
        cls.app = create_app()
        cls.client = cls.app.test_client()

    @classmethod
    def tearDownClass(cls):
        try:
            os.close(cls.temp_db_fd)
        except OSError:
            pass
        try:
            if os.path.exists(cls.temp_db_path):
                os.remove(cls.temp_db_path)
        except OSError:
            pass  # On Windows, temp file is cleared on process exit

    def test_01_parse_and_confirm_sale(self):
        """1. '500 rupees sale' -> preview -> confirm -> saved as SALE."""
        # Initial sales before
        stats_before = self.client.get('/api/dashboard/stats').get_json()['metrics']
        initial_sales = stats_before['today_sales']

        # Parse step (preview)
        parse_res = self.client.post('/api/parse-speech', json={'transcript': '500 rupees sale'})
        self.assertEqual(parse_res.status_code, 200)
        parsed = parse_res.get_json()['data']
        self.assertEqual(parsed['intent'], 'SALE')
        self.assertEqual(parsed['amount'], 500.0)
        self.assertFalse(parsed['needs_clarification'])

        # Confirm step
        confirm_res = self.client.post('/api/transactions/confirm', json={
            'intent': parsed['intent'],
            'amount': parsed['amount'],
            'customer_name': parsed['customer_name'],
            'description': parsed['description'],
            'raw_voice_input': parsed['original_transcript']
        })
        self.assertEqual(confirm_res.status_code, 201)
        confirm_data = confirm_res.get_json()
        self.assertTrue(confirm_data['success'])
        self.assertEqual(confirm_data['intent'], 'SALE')
        self.assertEqual(confirm_data['amount_paise'], 50000)

        # Verify dashboard sales increased by exactly 500
        stats_after = self.client.get('/api/dashboard/stats').get_json()['metrics']
        self.assertEqual(stats_after['today_sales'], initial_sales + 500.0)

    def test_02_parse_and_confirm_expense(self):
        """2. 'Tea expense 100 rupees' -> preview -> confirm -> saved as EXPENSE."""
        stats_before = self.client.get('/api/dashboard/stats').get_json()['metrics']
        initial_expenses = stats_before['today_expenses']

        # Parse step
        parse_res = self.client.post('/api/parse-speech', json={'transcript': 'Tea expense 100 rupees'})
        self.assertEqual(parse_res.status_code, 200)
        parsed = parse_res.get_json()['data']
        self.assertEqual(parsed['intent'], 'EXPENSE')
        self.assertEqual(parsed['amount'], 100.0)

        # Confirm step
        confirm_res = self.client.post('/api/transactions/confirm', json={
            'intent': parsed['intent'],
            'amount': parsed['amount'],
            'customer_name': parsed['customer_name'],
            'description': parsed['description'],
            'raw_voice_input': parsed['original_transcript']
        })
        self.assertEqual(confirm_res.status_code, 201)

        # Verify dashboard expenses increased by 100
        stats_after = self.client.get('/api/dashboard/stats').get_json()['metrics']
        self.assertEqual(stats_after['today_expenses'], initial_expenses + 100.0)

    def test_03_credit_given_to_ramesh(self):
        """3. 'Ramesh ge 500 rupees udhari kotte' -> preview -> confirm -> saved as CREDIT_GIVEN."""
        # Initial sales before
        stats_before = self.client.get('/api/dashboard/stats').get_json()['metrics']
        sales_before = stats_before['today_sales']

        # Parse step
        parse_res = self.client.post('/api/parse-speech', json={'transcript': 'Ramesh ge 500 rupees udhari kotte'})
        self.assertEqual(parse_res.status_code, 200)
        parsed = parse_res.get_json()['data']
        self.assertEqual(parsed['intent'], 'CREDIT_GIVEN')
        self.assertEqual(parsed['customer_name'], 'Ramesh')
        self.assertEqual(parsed['amount'], 500.0)

        # Confirm step
        confirm_res = self.client.post('/api/transactions/confirm', json={
            'intent': parsed['intent'],
            'amount': parsed['amount'],
            'customer_name': parsed['customer_name'],
            'description': parsed['description'],
            'raw_voice_input': parsed['original_transcript']
        })
        self.assertEqual(confirm_res.status_code, 201)
        confirm_data = confirm_res.get_json()
        self.assertTrue(confirm_data['success'])
        self.assertEqual(confirm_data['new_balance'], 500.0)

        # RULE 6 Check: Credit given must NOT increase sales
        stats_after = self.client.get('/api/dashboard/stats').get_json()['metrics']
        self.assertEqual(stats_after['today_sales'], sales_before, "Credit given must NOT increase sales total")

    def test_04_and_05_repayment_and_ramesh_balance(self):
        """4 & 5. 'Ramesh paid back 200 rupees' -> saved as REPAYMENT -> Ramesh balance is ₹300."""
        # Sales before
        stats_before = self.client.get('/api/dashboard/stats').get_json()['metrics']
        sales_before = stats_before['today_sales']

        # Parse step
        parse_res = self.client.post('/api/parse-speech', json={'transcript': 'Ramesh paid back 200 rupees'})
        self.assertEqual(parse_res.status_code, 200)
        parsed = parse_res.get_json()['data']
        self.assertEqual(parsed['intent'], 'REPAYMENT')
        self.assertEqual(parsed['customer_name'], 'Ramesh')
        self.assertEqual(parsed['amount'], 200.0)

        # Confirm step
        confirm_res = self.client.post('/api/transactions/confirm', json={
            'intent': parsed['intent'],
            'amount': parsed['amount'],
            'customer_name': parsed['customer_name'],
            'description': parsed['description'],
            'raw_voice_input': parsed['original_transcript']
        })
        self.assertEqual(confirm_res.status_code, 201)
        confirm_data = confirm_res.get_json()
        self.assertTrue(confirm_data['success'])

        # RULE 5 Check: Ramesh's balance must be exactly ₹300 (500 - 200)
        self.assertEqual(confirm_data['new_balance'], 300.0, "Ramesh's balance must be ₹300 after 500 credit and 200 repayment")

        # Double check directly in customers table
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT current_balance FROM customers WHERE name LIKE 'Ramesh%'")
            db_balance = cursor.fetchone()[0]
            self.assertEqual(db_balance, 300.0)

        # RULE 7 Check: Repayment must NOT increase sales
        stats_after = self.client.get('/api/dashboard/stats').get_json()['metrics']
        self.assertEqual(stats_after['today_sales'], sales_before, "Repayment must NOT increase sales total")

    def test_08_cancel_does_not_save(self):
        """8. Cancel should not save anything."""
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM transactions")
            tx_count_before = cursor.fetchone()[0]

        # Merchant speaks or types, gets preview, but DOES NOT call /api/transactions/confirm
        parse_res = self.client.post('/api/parse-speech', json={'transcript': '999 rupees sale'})
        self.assertEqual(parse_res.status_code, 200)

        # Verify nothing was added to SQLite
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM transactions")
            tx_count_after = cursor.fetchone()[0]
            self.assertEqual(tx_count_before, tx_count_after, "Parsing alone must never save to database")

    def test_09_duplicate_prevention(self):
        """9. Clicking confirm repeatedly should not create duplicates."""
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM transactions")
            count_before = cursor.fetchone()[0]

        payload = {
            'intent': 'SALE',
            'amount': 250.0,
            'description': 'Rapid click test',
            'raw_voice_input': '250 rapid click sale',
            'language': 'en-IN'
        }

        # First click: 201 created
        res1 = self.client.post('/api/transactions/confirm', json=payload)
        self.assertEqual(res1.status_code, 201)
        self.assertFalse(res1.get_json()['duplicate_prevented'])

        # Second click immediately after (rapid double click): 200 OK duplicate prevented
        res2 = self.client.post('/api/transactions/confirm', json=payload)
        self.assertEqual(res2.status_code, 200)
        self.assertTrue(res2.get_json()['duplicate_prevented'])

        # Verify only 1 new transaction was added to SQLite
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM transactions")
            count_after = cursor.fetchone()[0]
            self.assertEqual(count_after, count_before + 1, "Duplicate click must not insert duplicate row")

    def test_12_unclear_amounts_require_clarification(self):
        """12. Unclear amounts should require clarification."""
        # Multiple amounts without clear intention
        res1 = self.client.post('/api/parse-speech', json={'transcript': 'Ramesh 500 and 700 sale'})
        data1 = res1.get_json()['data']
        self.assertTrue(data1['needs_clarification'])

        # Missing amount
        res2 = self.client.post('/api/parse-speech', json={'transcript': 'Ramesh ge udhari kotte'})
        data2 = res2.get_json()['data']
        self.assertTrue(data2['needs_clarification'])

    def test_13_repayment_cannot_exceed_outstanding(self):
        """Excessive repayment above balance must be rejected."""
        # Ramesh's balance is ₹300. Attempt to repay ₹400
        res = self.client.post('/api/transactions/confirm', json={
            'intent': 'REPAYMENT',
            'amount': 400.0,
            'customer_name': 'Ramesh',
            'description': 'Over-repayment attempt',
            'raw_voice_input': 'Ramesh paid back 400'
        })
        self.assertEqual(res.status_code, 400)
        self.assertFalse(res.get_json()['success'])
        self.assertIn("cannot exceed", res.get_json()['error'])


if __name__ == '__main__':
    unittest.main()

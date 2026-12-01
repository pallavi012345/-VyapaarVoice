"""Comprehensive Test Suite for Phase 5: Customer & Udhari Management.

Tests all requirements specified in Phase 5:
1. Add customer (Ramesh).
2. Give Ramesh Rs.500 credit.
3. Record Rs.200 repayment.
4. Verify Rs.300 outstanding.
5. Refresh / SQLite persistence verification.
6. Verify Udhari formula: Outstanding Balance = Total Credit - Total Repayments.
7. Verify repayment is never counted as sales.
8. Verify credit given is never counted as sales.
9. Test invalid repayment (repayment > outstanding credit).
10. Test customer search by name and phone.
11. Test customer profile editing.
12. Test customer deletion safety (preserving transaction history).
13. Test customer dedicated passbook / ledger history.
"""

import os
import unittest
import tempfile
import sqlite3

from app import create_app
from app.database import get_db


class TestPhase5CustomerUdhari(unittest.TestCase):
    """Integration test suite for Phase 5 Customer & Khata Management."""

    @classmethod
    def setUpClass(cls):
        # Create an isolated temporary SQLite database for testing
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
            pass

    def test_01_add_customer(self):
        """1. Add customer Ramesh with contact and Kannada name."""
        payload = {
            "name": "Ramesh Gowda",
            "kannada_name": "ರಮೇಶ್ ಗೌಡ",
            "phone": "9845011223",
            "address": "K.R. Circle, Mysuru"
        }
        res = self.client.post('/api/customers', json=payload)
        self.assertEqual(res.status_code, 201)
        data = res.get_json()
        self.assertTrue(data['success'])
        self.assertIn('customer_id', data)
        self.assertEqual(data['message'], "Customer 'Ramesh Gowda' added successfully to Khata.")

        # Duplicate name prevention
        dup_res = self.client.post('/api/customers', json=payload)
        self.assertEqual(dup_res.status_code, 400)
        self.assertIn("already exists", dup_res.get_json()['error'])

    def test_02_give_credit_500(self):
        """2. Give Ramesh Rs.500 credit."""
        # Find Ramesh Gowda's ID
        cust_res = self.client.get('/api/customers?search=Ramesh Gowda')
        cust = cust_res.get_json()['customers'][0]
        cust_id = cust['id']

        # Give 500 credit
        res = self.client.post(f'/api/customers/{cust_id}/credit', json={
            "amount": 500.0,
            "description": "5kg Rice on credit"
        })
        self.assertEqual(res.status_code, 201)
        data = res.get_json()
        self.assertTrue(data['success'])
        self.assertEqual(data['new_balance'], 500.0)

        # Direct SQLite verification
        with get_db() as conn:
            bal = conn.execute("SELECT current_balance FROM customers WHERE id = ?", (cust_id,)).fetchone()[0]
            self.assertEqual(bal, 500.0)

    def test_03_and_04_record_repayment_200_and_verify_300_balance(self):
        """3 & 4. Record Rs.200 repayment -> Verify Rs.300 outstanding balance."""
        cust_res = self.client.get('/api/customers?search=Ramesh Gowda')
        cust = cust_res.get_json()['customers'][0]
        cust_id = cust['id']

        # Record 200 repayment
        res = self.client.post(f'/api/customers/{cust_id}/repay', json={
            "amount": 200.0,
            "description": "Cash repayment"
        })
        self.assertEqual(res.status_code, 201)
        data = res.get_json()
        self.assertTrue(data['success'])
        self.assertEqual(data['new_balance'], 300.0)

        # 4. Verify Rs.300 outstanding balance in SQLite directly
        with get_db() as conn:
            bal = conn.execute("SELECT current_balance FROM customers WHERE id = ?", (cust_id,)).fetchone()[0]
            self.assertEqual(bal, 300.0, "Customer balance must be exactly Rs.300 after 500 credit and 200 repayment")

    def test_05_and_06_verify_persistence_and_dashboard_calculations(self):
        """5 & 6. Verify data persists and Udhari calculations match SQLite."""
        # Query Udhari summary via GET /api/customers
        res = self.client.get('/api/customers')
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        summary = data['udhari_summary']

        # Formula: Net Outstanding = Total Credit Given - Total Repayments
        # Verify credit was tracked
        self.assertGreaterEqual(summary['total_credit_given'], 500.0)
        self.assertGreaterEqual(summary['total_repaid'], 200.0)

        # Check Ramesh's customer row in table
        ramesh_row = next(c for c in data['customers'] if c['name'] == 'Ramesh Gowda')
        self.assertEqual(ramesh_row['total_credit'], 500.0)
        self.assertEqual(ramesh_row['total_paid'], 200.0)
        self.assertEqual(ramesh_row['current_balance'], 300.0)

    def test_07_repayments_and_credit_never_count_as_sales(self):
        """7 & 8. Verify repayments and credit given are never counted as sales."""
        # Get sales metric
        stats = self.client.get('/api/dashboard/stats').get_json()['metrics']
        today_sales = stats['today_sales']

        # Credit given (500) and Repayment (200) occurred above
        # Check that transactions table only counts 'SALE' for sales
        with get_db() as conn:
            actual_sales_sum = conn.execute(
                "SELECT COALESCE(SUM(total_amount), 0.0) FROM transactions WHERE tx_type = 'SALE' AND status = 'CONFIRMED'"
            ).fetchone()[0]
            self.assertEqual(today_sales, actual_sales_sum)

    def test_09_invalid_repayment_rejection(self):
        """9. Test invalid repayment (attempting to repay Rs.400 when owing Rs.300)."""
        cust_res = self.client.get('/api/customers?search=Ramesh Gowda')
        cust_id = cust_res.get_json()['customers'][0]['id']

        # Attempt to pay 400
        res = self.client.post(f'/api/customers/{cust_id}/repay', json={
            "amount": 400.0,
            "description": "Excess repayment"
        })
        self.assertEqual(res.status_code, 400)
        data = res.get_json()
        self.assertFalse(data['success'])
        self.assertIn("cannot exceed", data['error'].lower())

    def test_10_customer_search_and_editing(self):
        """10. Test customer search by name/phone and profile editing."""
        # Search by exact full name
        res_exact = self.client.get('/api/customers?search=Ramesh Gowda')
        self.assertEqual(len(res_exact.get_json()['customers']), 1)

        # Search by partial 'Ramesh' finds both Ramesh Kumar and Ramesh Gowda
        res_name = self.client.get('/api/customers?search=Ramesh')
        self.assertGreaterEqual(len(res_name.get_json()['customers']), 2)

        # Search by Phone
        res_phone = self.client.get('/api/customers?search=9845011223')
        self.assertEqual(len(res_phone.get_json()['customers']), 1)

        # Search by Kannada Name
        res_kn = self.client.get('/api/customers?search=ರಮೇಶ್ ಗೌಡ')
        self.assertEqual(len(res_kn.get_json()['customers']), 1)

        # Edit customer profile
        cust_id = res_exact.get_json()['customers'][0]['id']
        edit_res = self.client.put(f'/api/customers/{cust_id}', json={
            "name": "Ramesh Gowda Updated",
            "phone": "9999988888",
            "address": "Devaraja Market, Mysuru",
            "kannada_name": "ರಮೇಶ್ ಗೌಡ"
        })
        self.assertEqual(edit_res.status_code, 200)
        self.assertTrue(edit_res.get_json()['success'])

        # Verify in SQLite
        with get_db() as conn:
            row = conn.execute("SELECT name, phone, address FROM customers WHERE id = ?", (cust_id,)).fetchone()
            self.assertEqual(row['name'], "Ramesh Gowda Updated")
            self.assertEqual(row['phone'], "9999988888")
            self.assertEqual(row['address'], "Devaraja Market, Mysuru")

    def test_11_customer_passbook_ledger(self):
        """Verify dedicated customer passbook returns all ledger entries."""
        cust_res = self.client.get('/api/customers?search=Ramesh Gowda Updated')
        cust_id = cust_res.get_json()['customers'][0]['id']

        passbook_res = self.client.get(f'/api/customers/{cust_id}/transactions')
        self.assertEqual(passbook_res.status_code, 200)
        data = passbook_res.get_json()
        self.assertTrue(data['success'])
        self.assertEqual(len(data['transactions']), 2)  # 1 credit + 1 repayment
        self.assertEqual(data['summary']['total_credit'], 500.0)
        self.assertEqual(data['summary']['total_repaid'], 200.0)
        self.assertEqual(data['summary']['outstanding_balance'], 300.0)

    def test_12_customer_delete_safety(self):
        """Test customer deletion with active balance requires force/warning and preserves transactions."""
        cust_res = self.client.get('/api/customers?search=Ramesh Gowda Updated')
        cust_id = cust_res.get_json()['customers'][0]['id']

        # Normal delete without force when balance > 0 should prompt confirmation
        del_res = self.client.delete(f'/api/customers/{cust_id}')
        self.assertEqual(del_res.status_code, 400)
        self.assertTrue(del_res.get_json().get('requires_confirmation'))

        # Delete with force=true
        del_force = self.client.delete(f'/api/customers/{cust_id}?force=true')
        self.assertEqual(del_force.status_code, 200)
        self.assertTrue(del_force.get_json()['success'])

        # Verify customer deleted from customers table
        with get_db() as conn:
            check_cust = conn.execute("SELECT COUNT(*) FROM customers WHERE id = ?", (cust_id,)).fetchone()[0]
            self.assertEqual(check_cust, 0)

            # CRITICAL SAFETY CHECK: Transactions must NOT be deleted!
            tx_count = conn.execute("SELECT COUNT(*) FROM transactions WHERE raw_voice_input LIKE '%Ramesh Gowda%'").fetchone()[0]
            self.assertGreaterEqual(tx_count, 1, "Transaction history must be permanently preserved")


if __name__ == '__main__':
    unittest.main()

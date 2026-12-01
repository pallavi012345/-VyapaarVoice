"""Comprehensive verification script for Phase 4.1.

Verifies:
1. Exact 4 target sentences processing
2. Confirmation & DB isolation (cancel doesn't save, confirm saves once)
3. Dashboard accounting integrity (sales != profit, credit != sales, repayment != sales)
4. Direct SQLite database queries
5. Multilingual mode verification
"""

import os
import unittest
import tempfile
import sqlite3

from app import create_app
from app.database import get_db
from app.nlp import process_speech


class TestPhase41Verification(unittest.TestCase):
    """Rigorous verification of Phase 4.1 bug fixes and accounting rules."""

    @classmethod
    def setUpClass(cls):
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

    def test_01_verify_target_phrases_processing(self):
        """2. Verify Transaction Processing on the 4 mandatory sentences."""
        cases = [
            ("500 rupees sale.", "SALE", 500.0, None),
            ("Tea expense 100 rupees.", "EXPENSE", 100.0, None),
            ("Ramesh ge 500 rupees udhari kotte.", "CREDIT_GIVEN", 500.0, "Ramesh"),
            ("Ramesh paid back 200 rupees.", "REPAYMENT", 200.0, "Ramesh"),
        ]
        for phrase, expected_intent, expected_amt, expected_cust in cases:
            res = process_speech(phrase)
            self.assertEqual(res['intent'], expected_intent, f"Intent mismatch for '{phrase}'")
            self.assertEqual(res['amount'], expected_amt, f"Amount mismatch for '{phrase}'")
            if expected_cust:
                self.assertEqual(res['customer_name'], expected_cust, f"Customer mismatch for '{phrase}'")
            self.assertTrue(res['is_valid'], f"Sentence should be valid: '{phrase}'")

    def test_02_confirmation_and_database_isolation(self):
        """3. Verify Confirmation and Database rules."""
        with get_db() as conn:
            initial_count = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]

        # A. Parsing alone DOES NOT save
        p_res = self.client.post('/api/parse-speech', json={'transcript': '1500 rupees sale'})
        self.assertEqual(p_res.status_code, 200)

        with get_db() as conn:
            count_after_parse = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
            self.assertEqual(initial_count, count_after_parse, "Parse alone must never modify database")

        # B. Confirming saves EXACTLY once
        parsed = p_res.get_json()['data']
        c_res = self.client.post('/api/transactions/confirm', json={
            'intent': parsed['intent'],
            'amount': parsed['amount'],
            'raw_voice_input': parsed['original_transcript']
        })
        self.assertEqual(c_res.status_code, 201)

        with get_db() as conn:
            count_after_confirm = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
            self.assertEqual(count_after_confirm, initial_count + 1, "Confirm must save exactly once")

            # Verify SQLite record directly
            row = conn.execute("SELECT * FROM transactions WHERE id = ?", (c_res.get_json()['transaction_id'],)).fetchone()
            self.assertIsNotNone(row)
            self.assertEqual(row['tx_type'], 'SALE')
            self.assertEqual(row['total_amount'], 1500.0)
            self.assertEqual(row['amount_paise'], 150000)

    def test_03_dashboard_accounting_integrity(self):
        """4. Verify Dashboard Calculations & Accounting Rules."""
        # Get baseline
        stats_base = self.client.get('/api/dashboard/stats').get_json()['metrics']
        base_sales = stats_base['today_sales']
        base_credit = stats_base['outstanding_credit']

        # Give Credit of 500 to Suresh
        res_credit = self.client.post('/api/transactions/confirm', json={
            'intent': 'CREDIT_GIVEN',
            'amount': 500.0,
            'customer_name': 'Suresh Gowda',
            'raw_voice_input': 'Suresh ge 500 udhari kotte'
        })
        self.assertEqual(res_credit.status_code, 201)

        stats_after_credit = self.client.get('/api/dashboard/stats').get_json()['metrics']
        # Rule: Credit given is NOT sales
        self.assertEqual(stats_after_credit['today_sales'], base_sales, "Credit given must NOT increase sales")
        # Rule: Outstanding credit must reflect credit given
        self.assertEqual(stats_after_credit['outstanding_credit'], base_credit + 500.0, "Credit given must increase outstanding credit")

        # Repayment of 200 from Suresh
        res_repay = self.client.post('/api/transactions/confirm', json={
            'intent': 'REPAYMENT',
            'amount': 200.0,
            'customer_name': 'Suresh Gowda',
            'raw_voice_input': 'Suresh paid back 200'
        })
        self.assertEqual(res_repay.status_code, 201)

        stats_after_repay = self.client.get('/api/dashboard/stats').get_json()['metrics']
        # Rule: Repayment is NOT sales
        self.assertEqual(stats_after_repay['today_sales'], base_sales, "Repayment must NOT increase sales")
        # Rule: Outstanding credit must reflect repayment (500 - 200 = 300)
        self.assertEqual(stats_after_repay['outstanding_credit'], base_credit + 300.0, "Outstanding credit must reflect repayment")

        # Directly query SQLite customer balance
        with get_db() as conn:
            suresh_balance = conn.execute("SELECT current_balance FROM customers WHERE name LIKE 'Suresh%'").fetchone()[0]
            self.assertEqual(suresh_balance, 300.0, "Suresh balance must be 300.0 directly in SQLite")

    def test_04_verify_multilingual_modes(self):
        """5. Verify Language Modes."""
        modes = [
            ("ಕನ್ನಡ (kn-IN)", "ಇವತ್ತು 500 ರೂಪಾಯಿ ಮಾರಾಟ ಆಯ್ತು", "SALE", 500.0, "kn"),
            ("Kanglish", "ivattu 500 sale aaytu", "SALE", 500.0, "kanglish"),
            ("Indian English", "Today 500 rupees sale", "SALE", 500.0, "en-IN"),
            ("हिंदी (hi-IN)", "आज 500 रुपये बिक्री हुई", "SALE", 500.0, "hi")
        ]
        for mode_name, sentence, exp_intent, exp_amt, exp_lang in modes:
            res = process_speech(sentence)
            self.assertEqual(res['intent'], exp_intent, f"Failed in {mode_name}")
            self.assertEqual(res['amount'], exp_amt, f"Failed in {mode_name}")
            self.assertEqual(res['language_detected'], exp_lang, f"Failed in {mode_name}")


if __name__ == '__main__':
    unittest.main()

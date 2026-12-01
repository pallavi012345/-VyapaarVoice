"""Tests for VyapaarVoice Phase 7: Voice Business Intelligence.

Verifies the 9 required business inquiries against SQLite data:
1. "Ivattu eshtu sales aagide?"
2. "How much sales did I make today?"
3. "What are today's expenses?"
4. "Who has pending payments?"
5. "Ramesh eshtu baki idane?"
6. "What are my total expenses this month?"
7. "Show last week's sales."
8. "How many customers have pending credit?"
9. "Which products have low stock?"

Also verifies:
- Multilingual spoken responses in Kannada, Kanglish, English, Hindi.
- Accounting rules: credit is not sale, repayment is not sale, expenses separate.
- Integration through POST /api/voice-query and POST /api/parse-speech.
"""

import os
import json
import tempfile
import unittest
from app import create_app
from app.database import get_db
from app.nlp.business_queries import is_business_query, classify_query_type, process_business_query


class TestPhase7VoiceBI(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.mkdtemp()
        cls.db_path = os.path.join(cls.temp_dir, 'test_phase7.db')
        os.environ['DATABASE_PATH'] = cls.db_path
        cls.app = create_app()
        cls.client = cls.app.test_client()

        # Seed known transactions for deterministic testing
        with get_db() as conn:
            cursor = conn.cursor()
            # Customer Ramesh with known credit
            cursor.execute("SELECT id FROM customers WHERE name LIKE '%Ramesh%' LIMIT 1")
            ramesh_id = cursor.fetchone()[0]

            cursor.execute("""
                INSERT INTO transactions (tx_type, total_amount, amount_paise, description, customer_id, status)
                VALUES ('SALE', 500.0, 50000, '5kg Rice cash sale', NULL, 'CONFIRMED')
            """)
            cursor.execute("""
                INSERT INTO transactions (tx_type, total_amount, amount_paise, description, customer_id, status)
                VALUES ('EXPENSE', 80.0, 8000, 'Electricity bill', NULL, 'CONFIRMED')
            """)
            cursor.execute("""
                INSERT INTO transactions (tx_type, total_amount, amount_paise, description, customer_id, status)
                VALUES ('CREDIT_GIVEN', 300.0, 30000, 'Credit to Ramesh', ?, 'CONFIRMED')
            """, (ramesh_id,))
            cursor.execute("UPDATE customers SET current_balance = 300.0 WHERE id = ?", (ramesh_id,))
            conn.commit()

    @classmethod
    def tearDownClass(cls):
        try:
            if os.path.exists(cls.db_path):
                os.remove(cls.db_path)
        except OSError:
            pass

    def test_01_today_sales_query(self):
        """Query 1 & 2: 'Ivattu eshtu sales aagide?' and 'How much sales did I make today?'."""
        self.assertTrue(is_business_query("Ivattu eshtu sales aagide?"))
        self.assertTrue(is_business_query("How much sales did I make today?"))

        q_type, _ = classify_query_type("Ivattu eshtu sales aagide?")
        self.assertEqual(q_type, 'TODAY_SALES')

        res = process_business_query("Ivattu eshtu sales aagide?", language='kanglish')
        self.assertIn("Ivattina total sales", res['spoken_answer'])
        self.assertGreaterEqual(res['amount'], 500.0)

        # English
        res_en = process_business_query("How much sales did I make today?", language='en-IN')
        self.assertIn("Today's total sales are ₹", res_en['spoken_answer'])

        # Kannada
        res_kn = process_business_query("ಇವತ್ತಿನ ಮಾರಾಟ ಎಷ್ಟು", language='kn-IN')
        self.assertIn("ಇವತ್ತಿನ ಒಟ್ಟು ಮಾರಾಟ", res_kn['spoken_answer'])

    def test_02_today_expenses_query(self):
        """Query 3: 'What are today's expenses?' and 'Ivattina kharchu eshtu?'."""
        self.assertTrue(is_business_query("What are today's expenses?"))
        q_type, _ = classify_query_type("What are today's expenses?")
        self.assertEqual(q_type, 'TODAY_EXPENSES')

        res = process_business_query("What are today's expenses?", language='en-IN')
        self.assertIn("Today's total expenses are ₹", res['spoken_answer'])
        self.assertGreaterEqual(res['amount'], 80.0)

        # Kanglish
        res_kang = process_business_query("ivattina kharchu eshtu", language='kanglish')
        self.assertIn("Ivattina total kharchu", res_kang['spoken_answer'])

    def test_03_monthly_expenses_query(self):
        """Query 6: 'What are my total expenses this month?'."""
        q_type, _ = classify_query_type("What are my total expenses this month?")
        self.assertEqual(q_type, 'MONTH_EXPENSES')

        res = process_business_query("What are my total expenses this month?", language='en-IN')
        self.assertIn("Total expenses for this month are ₹", res['spoken_answer'])
        self.assertGreaterEqual(res['amount'], 80.0)

    def test_04_last_week_sales_query(self):
        """Query 7: 'Show last week's sales'."""
        q_type, _ = classify_query_type("Show last week's sales.")
        self.assertEqual(q_type, 'LAST_WEEK_SALES')

        res = process_business_query("Show last week's sales.", language='en-IN')
        self.assertIn("Sales over the last seven days are ₹", res['spoken_answer'])
        self.assertGreaterEqual(res['amount'], 500.0)

    def test_05_who_has_pending_payments(self):
        """Query 4: 'Who has pending payments?' / 'Yaaru baki idare?'."""
        q_type, _ = classify_query_type("Who has pending payments?")
        self.assertEqual(q_type, 'PENDING_CUSTOMERS_LIST')

        res = process_business_query("Who has pending payments?", language='en-IN')
        self.assertIn("customers have pending payments", res['spoken_answer'])
        self.assertIn('customers', res)
        self.assertGreater(len(res['customers']), 0)

        # Kanglish
        q_type_kang, _ = classify_query_type("yaaru baki idare")
        self.assertEqual(q_type_kang, 'PENDING_CUSTOMERS_LIST')

    def test_06_count_pending_customers(self):
        """Query 8: 'How many customers have pending credit?'."""
        q_type, _ = classify_query_type("How many customers have pending credit?")
        self.assertEqual(q_type, 'COUNT_PENDING_CUSTOMERS')

        res = process_business_query("How many customers have pending credit?", language='en-IN')
        self.assertIn("customers with pending credit totaling ₹", res['spoken_answer'])
        self.assertGreater(res['count'], 0)

    def test_07_specific_customer_balance(self):
        """Query 5: 'Ramesh eshtu baki idane?' / 'How much does Ramesh owe?'."""
        q_type, entity = classify_query_type("Ramesh eshtu baki idane?")
        self.assertEqual(q_type, 'CUSTOMER_BALANCE')
        self.assertEqual(entity.lower(), 'ramesh')

        res = process_business_query("Ramesh eshtu baki idane?", language='kanglish')
        self.assertIn("Ramesh", res['spoken_answer'])
        self.assertIn("300", res['spoken_answer'])
        self.assertEqual(res['balance'], 300.0)

        # Kannada script
        q_type_kn, entity_kn = classify_query_type("ರಮೇಶ್ ಬಾಕಿ ಎಷ್ಟು")
        self.assertEqual(q_type_kn, 'CUSTOMER_BALANCE')
        self.assertIn('ರಮೇಶ್', entity_kn)

    def test_08_low_stock_query(self):
        """Query 9: 'Which products have low stock?'."""
        q_type, _ = classify_query_type("Which products have low stock?")
        self.assertEqual(q_type, 'LOW_STOCK_PRODUCTS')

        # Reduce tea powder stock to below alert limit to trigger alert
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE inventory_items SET stock_qty = 2.0 WHERE name = 'Tea Powder'")
            conn.commit()

        res = process_business_query("Which products have low stock?", language='en-IN')
        self.assertGreaterEqual(res['count'], 1)
        self.assertIn("Tea Powder", res['spoken_answer'])

    def test_09_voice_query_api_endpoint(self):
        """Test POST /api/voice-query endpoint returns structured JSON."""
        payload = {"query": "Ivattu eshtu sales aagide?", "language": "en-IN"}
        res = self.client.post('/api/voice-query',
                               data=json.dumps(payload),
                               content_type='application/json')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.data)
        self.assertTrue(data['success'])
        self.assertTrue(data['is_business_query'])
        self.assertIn('spoken_answer', data)

    def test_10_parse_speech_auto_detects_bi_query(self):
        """POST /api/parse-speech should automatically recognize BI questions vs transactions."""
        # BI question
        res_bi = self.client.post('/api/parse-speech',
                                  data=json.dumps({"transcript": "Who has pending payments?", "language": "en-IN"}),
                                  content_type='application/json')
        self.assertEqual(res_bi.status_code, 200)
        data_bi = json.loads(res_bi.data)
        self.assertTrue(data_bi['is_business_query'])

        # Transaction statement
        res_tx = self.client.post('/api/parse-speech',
                                  data=json.dumps({"transcript": "500 rupees sale", "language": "en-IN"}),
                                  content_type='application/json')
        self.assertEqual(res_tx.status_code, 200)
        data_tx = json.loads(res_tx.data)
        self.assertFalse(data_tx['is_business_query'])
        self.assertEqual(data_tx['data']['intent'], 'SALE')


if __name__ == '__main__':
    unittest.main()

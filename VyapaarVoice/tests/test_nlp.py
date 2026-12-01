"""Automated Unit Test Suite for VyapaarVoice Multilingual NLP Engine (Phase 2).

Tests:
1. Speech cleaning and filler removal
2. Negation preservation
3. Number and money extraction (digits, words, fractions, multipliers)
4. Currency in integer paise conversion
5. Spoken speech corrections ("No, not 500, 700", "500 alla 700")
6. Sale detection across all 4 modes (Kannada, Kanglish, Hindi, Indian English)
7. Expense detection
8. Credit given detection
9. Repayment detection (ensuring strict boundary from sales/credit)
10. Customer name extraction
11. Missing amount clarification guardrail
12. Missing customer name clarification guardrail
13. Multiple ambiguous amounts clarification guardrail
14. Negation / Cancellation command detection
15. Ambiguous / Unknown input clarification
"""

import unittest
from app.nlp.cleaner import clean_speech_text
from app.nlp.number_parser import extract_amounts, detect_correction
from app.nlp.intent_extractor import classify_intent, extract_customer_name
from app.nlp import process_speech


class TestSpeechCleaner(unittest.TestCase):
    """Tests for Speech Cleaner module."""

    def test_filler_removal_english(self):
        raw = "umm hmm 500 rupees sale please"
        cleaned = clean_speech_text(raw)
        self.assertEqual(cleaned, "500 rupees sale")

    def test_filler_removal_kannada(self):
        raw = "ಅಂ ಹ್ಮ್ 200 ರೂಪಾಯಿ ಖರ್ಚು"
        cleaned = clean_speech_text(raw)
        self.assertEqual(cleaned, "200 ರೂಪಾಯಿ ಖರ್ಚು")

    def test_negation_preservation_kannada(self):
        # 'alla', 'beda', 'illa' must NEVER be stripped
        raw = "500 alla 700 kodi"
        cleaned = clean_speech_text(raw)
        self.assertIn("alla", cleaned)
        self.assertIn("500", cleaned)
        self.assertIn("700", cleaned)

    def test_negation_preservation_english(self):
        raw = "No not 500 rupees"
        cleaned = clean_speech_text(raw)
        self.assertIn("not", cleaned.lower())
        self.assertIn("no", cleaned.lower())

    def test_safe_stutter_removal(self):
        raw = "Ramesh Ramesh 500 sale sale aaytu"
        cleaned = clean_speech_text(raw)
        self.assertEqual(cleaned, "Ramesh 500 sale aaytu")


class TestNumberAndMoneyParser(unittest.TestCase):
    """Tests for Number, Multiplier, and Money Extraction."""

    def test_standard_digits(self):
        res = extract_amounts("500 rupees")
        self.assertEqual(res.amount, 500.0)
        self.assertEqual(res.amount_paise, 50000)

    def test_kannada_words_aidu_nooru(self):
        res = extract_amounts("ಐದು ನೂರು ರೂಪಾಯಿ")
        self.assertEqual(res.amount, 500.0)
        self.assertEqual(res.amount_paise, 50000)

    def test_hindi_words_paanch_sau(self):
        res = extract_amounts("paanch sau rupaye")
        self.assertEqual(res.amount, 500.0)
        self.assertEqual(res.amount_paise, 50000)

    def test_english_words_five_hundred(self):
        res = extract_amounts("five hundred rupees")
        self.assertEqual(res.amount, 500.0)
        self.assertEqual(res.amount_paise, 50000)

    def test_kannada_ondu_saavira(self):
        res = extract_amounts("ondu saavira")
        self.assertEqual(res.amount, 1000.0)
        self.assertEqual(res.amount_paise, 100000)

    def test_kannada_eradu_saavira(self):
        res = extract_amounts("eradu saavira")
        self.assertEqual(res.amount, 2000.0)
        self.assertEqual(res.amount_paise, 200000)

    def test_english_two_thousand(self):
        res = extract_amounts("2 thousand")
        self.assertEqual(res.amount, 2000.0)

    def test_decimal_multiplier_1_point_5_thousand(self):
        res = extract_amounts("1.5 thousand")
        self.assertEqual(res.amount, 1500.0)
        self.assertEqual(res.amount_paise, 150000)

    def test_abbreviation_multiplier_2k(self):
        res = extract_amounts("2k rupees")
        self.assertEqual(res.amount, 2000.0)

    def test_speech_correction_not_500_700(self):
        res = extract_amounts("No, not 500, 700")
        self.assertTrue(res.has_correction)
        self.assertEqual(res.corrected_from, 500.0)
        self.assertEqual(res.amount, 700.0)
        self.assertEqual(res.amount_paise, 70000)

    def test_speech_correction_kanglish_alla(self):
        res = extract_amounts("500 alla 700")
        self.assertTrue(res.has_correction)
        self.assertEqual(res.corrected_from, 500.0)
        self.assertEqual(res.amount, 700.0)

    def test_speech_correction_hindi_nahi(self):
        res = extract_amounts("500 nahi 700")
        self.assertTrue(res.has_correction)
        self.assertEqual(res.corrected_from, 500.0)
        self.assertEqual(res.amount, 700.0)

    def test_multiple_amounts_clarification(self):
        # 500 and 200 without correction must trigger ambiguity
        res = extract_amounts("500 and 200 rupees")
        self.assertTrue(res.is_ambiguous)
        self.assertIsNone(res.amount)


class TestIntentAndEntityExtraction(unittest.TestCase):
    """Tests for Intent detection and Customer Name extraction."""

    def test_kanglish_sale(self):
        res = process_speech("ivattu 500 sale aaytu")
        self.assertEqual(res["intent"], "SALE")
        self.assertEqual(res["amount"], 500.0)
        self.assertEqual(res["amount_paise"], 50000)
        self.assertEqual(res["date_reference"], "today")
        self.assertEqual(res["language_detected"], "kanglish")
        self.assertTrue(res["is_valid"])

    def test_kannada_script_sale(self):
        res = process_speech("ಇವತ್ತು 500 ರೂಪಾಯಿ ಮಾರಾಟ ಆಯ್ತು")
        self.assertEqual(res["intent"], "SALE")
        self.assertEqual(res["amount"], 500.0)
        self.assertEqual(res["language_detected"], "kn")
        self.assertEqual(res["date_reference"], "today")
        self.assertTrue(res["is_valid"])

    def test_hindi_sale(self):
        res = process_speech("आज 500 रुपये बिक्री हुई")
        self.assertEqual(res["intent"], "SALE")
        self.assertEqual(res["amount"], 500.0)
        self.assertEqual(res["language_detected"], "hi")
        self.assertEqual(res["date_reference"], "today")
        self.assertTrue(res["is_valid"])

    def test_indian_english_sale(self):
        res = process_speech("Today 500 rupees sale")
        self.assertEqual(res["intent"], "SALE")
        self.assertEqual(res["amount"], 500.0)
        self.assertEqual(res["language_detected"], "en-IN")
        self.assertEqual(res["date_reference"], "today")
        self.assertTrue(res["is_valid"])

    def test_expense_tea(self):
        res = process_speech("Tea ge 100 rupees kharchu")
        self.assertEqual(res["intent"], "EXPENSE")
        self.assertEqual(res["amount"], 100.0)
        self.assertIn("Tea", res["description"])
        self.assertTrue(res["is_valid"])

    def test_expense_petrol(self):
        res = process_speech("petrol kharchu 200")
        self.assertEqual(res["intent"], "EXPENSE")
        self.assertEqual(res["amount"], 200.0)
        self.assertTrue(res["is_valid"])

    def test_credit_given_kanglish(self):
        res = process_speech("Ramesh ge 500 udhari kotte")
        self.assertEqual(res["intent"], "CREDIT_GIVEN")
        self.assertEqual(res["amount"], 500.0)
        self.assertEqual(res["customer_name"], "Ramesh")
        self.assertTrue(res["is_valid"])

    def test_credit_given_hindi(self):
        res = process_speech("Suresh ko 300 udhaar diya")
        self.assertEqual(res["intent"], "CREDIT_GIVEN")
        self.assertEqual(res["amount"], 300.0)
        self.assertEqual(res["customer_name"], "Suresh")
        self.assertTrue(res["is_valid"])

    def test_repayment_english(self):
        res = process_speech("Ramesh paid back 200 rupees")
        self.assertEqual(res["intent"], "REPAYMENT")
        self.assertEqual(res["amount"], 200.0)
        self.assertEqual(res["customer_name"], "Ramesh")
        self.assertTrue(res["is_valid"])

    def test_repayment_kanglish(self):
        res = process_speech("Manjunath inda 150 wapas bandide")
        self.assertEqual(res["intent"], "REPAYMENT")
        self.assertEqual(res["amount"], 150.0)
        self.assertEqual(res["customer_name"], "Manjunath")
        self.assertTrue(res["is_valid"])

    def test_repayment_strict_boundary(self):
        # Repayment must NEVER be classified as SALE or CREDIT_GIVEN
        intent, _, _ = classify_intent("Ramesh paid back 200 rupees")
        self.assertEqual(intent, "REPAYMENT")
        self.assertNotEqual(intent, "SALE")
        self.assertNotEqual(intent, "CREDIT_GIVEN")


class TestSafetyGuardrailsAndClarifications(unittest.TestCase):
    """Tests for zero-guessing safety rules and clarification prompts."""

    def test_missing_amount_clarification(self):
        res = process_speech("Ramesh ge udhari kotte")
        self.assertTrue(res["needs_clarification"])
        self.assertFalse(res["is_valid"])
        self.assertIn("amount", res["clarification_reason"].lower())

    def test_missing_customer_for_credit(self):
        res = process_speech("500 udhari kotte")
        self.assertTrue(res["needs_clarification"])
        self.assertFalse(res["is_valid"])
        self.assertIn("customer name", res["clarification_reason"].lower())

    def test_missing_customer_for_repayment(self):
        res = process_speech("paid back 300 rupees")
        self.assertTrue(res["needs_clarification"])
        self.assertFalse(res["is_valid"])
        self.assertIn("customer name", res["clarification_reason"].lower())

    def test_multiple_amounts_clarification(self):
        res = process_speech("Ramesh 500 and 700 sale aaytu")
        self.assertTrue(res["needs_clarification"])
        self.assertFalse(res["is_valid"])
        self.assertIn("multiple amounts", res["clarification_reason"].lower())

    def test_negation_cancellation_english(self):
        res = process_speech("Don't record sale of 500 rupees")
        self.assertTrue(res["needs_clarification"])
        self.assertFalse(res["is_valid"])
        self.assertIn("cancellation", res["clarification_reason"].lower())

    def test_negation_cancellation_kanglish(self):
        res = process_speech("500 sale madbeda")
        self.assertTrue(res["needs_clarification"])
        self.assertFalse(res["is_valid"])
        self.assertIn("cancellation", res["clarification_reason"].lower())

    def test_ambiguous_unknown_intent(self):
        res = process_speech("Hello namaskara how are you 500")
        self.assertTrue(res["needs_clarification"])
        self.assertFalse(res["is_valid"])
        self.assertIn("transaction type", res["clarification_reason"].lower())


class TestApiEndpoint(unittest.TestCase):
    """Tests for Flask API endpoints (Phase 2 & Phase 3)."""

    def setUp(self):
        from app import create_app
        self.app = create_app()
        self.client = self.app.test_client()

    def test_parse_speech_endpoint_success(self):
        res = self.client.post('/api/parse-speech', json={'transcript': 'Ramesh ge 500 udhari kotte'})
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data['success'])
        self.assertEqual(data['data']['intent'], 'CREDIT_GIVEN')
        self.assertEqual(data['data']['amount'], 500.0)
        self.assertEqual(data['data']['customer_name'], 'Ramesh')

    def test_parse_speech_endpoint_empty(self):
        res = self.client.post('/api/parse-speech', json={})
        self.assertEqual(res.status_code, 400)

    def test_dashboard_stats_endpoint(self):
        res = self.client.get('/api/dashboard/stats')
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data['success'])
        self.assertIn('metrics', data)
        self.assertIn('today_sales', data['metrics'])
        self.assertIn('recent_transactions', data)

    def test_transaction_confirm_sale(self):
        payload = {
            'intent': 'SALE',
            'amount': 350.0,
            'description': 'Daily groceries cash sale',
            'raw_voice_input': '350 sale aaytu',
            'language': 'kanglish'
        }
        res = self.client.post('/api/transactions/confirm', json=payload)
        self.assertEqual(res.status_code, 201)
        data = res.get_json()
        self.assertTrue(data['success'])
        self.assertEqual(data['intent'], 'SALE')
        self.assertEqual(data['amount'], 350.0)

    def test_transaction_confirm_credit_updates_balance(self):
        # Initial check on Ramesh's balance
        cust_res = self.client.get('/api/customers')
        customers = cust_res.get_json()['customers']
        ramesh = next(c for c in customers if 'Ramesh' in c['name'])
        prev_balance = ramesh['current_balance']

        # Confirm 500 udhari
        payload = {
            'intent': 'CREDIT_GIVEN',
            'amount': 500.0,
            'customer_name': 'Ramesh Kumar',
            'description': 'Credit given to Ramesh',
            'raw_voice_input': 'Ramesh ge 500 udhari kotte',
            'language': 'kanglish'
        }
        res = self.client.post('/api/transactions/confirm', json=payload)
        self.assertEqual(res.status_code, 201)
        data = res.get_json()
        self.assertTrue(data['success'])
        self.assertEqual(data['new_balance'], prev_balance + 500.0)

    def test_transaction_confirm_repayment_updates_balance(self):
        # Repayment of 200
        payload = {
            'intent': 'REPAYMENT',
            'amount': 200.0,
            'customer_name': 'Ramesh Kumar',
            'description': 'Repayment from Ramesh',
            'raw_voice_input': 'Ramesh paid back 200 rupees',
            'language': 'en-IN'
        }
        res = self.client.post('/api/transactions/confirm', json=payload)
        self.assertEqual(res.status_code, 201)
        data = res.get_json()
        self.assertTrue(data['success'])

    def test_transaction_confirm_missing_customer_for_credit_rejected(self):
        payload = {
            'intent': 'CREDIT_GIVEN',
            'amount': 500.0,
            'customer_name': '',  # Missing
            'raw_voice_input': '500 udhari'
        }
        res = self.client.post('/api/transactions/confirm', json=payload)
        self.assertEqual(res.status_code, 400)
        self.assertFalse(res.get_json()['success'])


if __name__ == '__main__':
    unittest.main()

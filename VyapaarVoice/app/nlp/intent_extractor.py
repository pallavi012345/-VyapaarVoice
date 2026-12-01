"""Business Intent and Entity Extraction Module for VyapaarVoice.

Identifies:
- Transaction Intent: SALE, EXPENSE, CREDIT_GIVEN, REPAYMENT
- Customer Name
- Product / Expense Description
- Date Reference
- Confidence Score
"""

import re
from typing import Dict, List, Optional, Tuple, NamedTuple

from app.nlp.normalizer import (
    INTENT_SYNONYMS,
    DATE_MAPPINGS,
    extract_date_reference,
    match_item_in_text
)

# Known common names in Karnataka retail context
COMMON_CUSTOMER_NAMES = [
    "Ramesh", "Suresh", "Manjunath", "Lakshmi", "Anand", "Mahesh", "Ganesh",
    "Priya", "Pooja", "Ravi", "Kumar", "Gowda", "Kavitha", "Swathi", "Deepak",
    "ರಮೇಶ್", "ಸುರೇಶ್", "ಮಂಜುನಾಥ್", "ಲಕ್ಷ್ಮಿ", "ಆನಂದ್", "ಮಹೇಶ್", "ಗಣೇಶ್",
    "रमेश", "सुरेश", "मंजूनाथ", "आनंद", "लक्ष्मी"
]

# Common expense categories
EXPENSE_KEYWORDS = [
    "tea", "chaha", "chai", "coffee", "tiffin", "breakfast", "lunch", "snacks",
    "rent", "electricity", "current bill", "power bill", "petrol", "diesel",
    "auto", "transport", "freight", "coolie", "hamali", "packaging", "cleaning",
    "repair", "maintenance", "mobile recharge", "recharge", "stationary"
]


class ExtractedEntities(NamedTuple):
    intent: str
    customer_name: Optional[str]
    description: str
    date_reference: Optional[str]
    confidence: float
    intent_matched_token: Optional[str]


def extract_customer_name(text: str) -> Optional[str]:
    """Extracts customer name using syntactic markers across Kannada, Kanglish, Hindi, and English.

    Markers:
    - Kanglish: "<Name> ge", "<Name>ge", "<Name> inda", "<Name> kottru"
    - Kannada: "<Name>ಗೆ", "<Name>ರಿಂದ"
    - Hindi: "<Name> ko", "<Name> ne", "<Name> ka", "<Name> को", "<Name> ने"
    - English: "to <Name>", "from <Name>", "<Name> paid", "<Name> returned"
    """
    # 1. Pattern: <Name> ge / <Name>ge / <Name>ಗೆ (Kannada dative suffix)
    m_ge = re.search(r'\b([A-Z][a-zA-Z]+|\b[\u0C80-\u0CFF]+)\s*(?:ge|ಗೆ)\b', text, re.IGNORECASE)
    if m_ge:
        cand = m_ge.group(1).strip()
        # Avoid false positives like "Tea ge", "bill ge"
        if cand.lower() not in EXPENSE_KEYWORDS and cand.lower() not in ["sale", "credit", "cash"]:
            return cand.capitalize() if cand.isascii() else cand

    # 2. Pattern: <Name> inda / <Name>inda / <Name>ರಿಂದ (Kannada instrumental/ablative - received from)
    m_inda = re.search(r'\b([A-Z][a-zA-Z]+|\b[\u0C80-\u0CFF]+)\s*(?:inda|ರಿಂದ)\b', text, re.IGNORECASE)
    if m_inda:
        cand = m_inda.group(1).strip()
        if cand.lower() not in EXPENSE_KEYWORDS:
            return cand.capitalize() if cand.isascii() else cand

    # 3. Pattern: <Name> ko / <Name> को / <Name> ne / <Name> ने (Hindi)
    m_hi = re.search(r'\b([A-Z][a-zA-Z]+|\b[\u0900-\u097F]+)\s*(?:ko|ne|ka|को|ने|का)\b', text, re.IGNORECASE)
    if m_hi:
        cand = m_hi.group(1).strip()
        if cand.lower() not in EXPENSE_KEYWORDS:
            return cand.capitalize() if cand.isascii() else cand

    # 4. Pattern: English "to <Name>", "from <Name>", "<Name> paid back", "<Name> paid"
    m_en = re.search(r'(?:to|from)\s+([A-Z][a-zA-Z]+)', text)
    if m_en:
        return m_en.group(1).capitalize()

    m_paid = re.search(r'\b([A-Z][a-zA-Z]+)\s+(?:paid|repaid|returned|gave|took)\b', text)
    if m_paid:
        cand = m_paid.group(1)
        if cand.lower() not in ["customer", "he", "she", "they", "i"]:
            return cand.capitalize()

    # 5. Fallback: match known customer dictionary
    for known in COMMON_CUSTOMER_NAMES:
        pattern = r'(?:\b|^)' + re.escape(known) + r'(?:\b|$)'
        if re.search(pattern, text, re.IGNORECASE):
            return known.capitalize() if known.isascii() else known

    return None


def extract_description(text: str, intent: str, customer_name: Optional[str] = None) -> str:
    """Derives a descriptive summary of the transaction."""
    text_clean = text.strip()

    # Check for known expense keywords
    for exp in EXPENSE_KEYWORDS:
        if re.search(r'(?:\b|^)' + re.escape(exp) + r'(?:\b|$)', text_clean, re.IGNORECASE):
            return f"{exp.capitalize()} expense"

    # Check for matched catalog items
    matched_item = match_item_in_text(text_clean)
    if matched_item:
        if intent == "SALE":
            return f"Sale: {matched_item}"
        elif intent == "CREDIT_GIVEN":
            return f"{matched_item} on credit"

    # Intent-based standard descriptions
    if intent == "CREDIT_GIVEN":
        return f"Credit given to {customer_name}" if customer_name else "Customer credit given"
    elif intent == "REPAYMENT":
        return f"Repayment from {customer_name}" if customer_name else "Credit repayment received"
    elif intent == "EXPENSE":
        return "General shop expense"
    elif intent == "SALE":
        return "Daily shop sale"

    return "Shop transaction"


def classify_intent(text: str) -> Tuple[str, float, Optional[str]]:
    """Classifies transaction intent with strict safety boundaries.

    Returns:
        (intent, confidence, matched_phrase)
        intent is one of: 'CREDIT_GIVEN', 'REPAYMENT', 'EXPENSE', 'SALE', 'UNKNOWN'
    """
    text_lower = text.lower()

    # Priority 1: Repayment (Must NEVER be confused with sale or credit given)
    for phrase in INTENT_SYNONYMS["REPAYMENT"]:
        if re.search(r'(?:\b|^)' + re.escape(phrase) + r'(?:\b|$)', text_lower):
            return ("REPAYMENT", 0.95, phrase)

    # Priority 2: Credit Given (Must NEVER be confused with sale)
    for phrase in INTENT_SYNONYMS["CREDIT_GIVEN"]:
        if re.search(r'(?:\b|^)' + re.escape(phrase) + r'(?:\b|$)', text_lower):
            return ("CREDIT_GIVEN", 0.95, phrase)

    # Priority 3: Expense
    for phrase in INTENT_SYNONYMS["EXPENSE"]:
        if re.search(r'(?:\b|^)' + re.escape(phrase) + r'(?:\b|$)', text_lower):
            return ("EXPENSE", 0.92, phrase)

    # Priority 4: Sale
    for phrase in INTENT_SYNONYMS["SALE"]:
        if re.search(r'(?:\b|^)' + re.escape(phrase) + r'(?:\b|$)', text_lower):
            return ("SALE", 0.90, phrase)

    # Check for standalone expense items (e.g. "Tea 50 rs", "Coffee 20")
    for exp in EXPENSE_KEYWORDS:
        if re.search(r'(?:\b|^)' + re.escape(exp) + r'(?:\b|$)', text_lower):
            return ("EXPENSE", 0.75, exp)

    return ("UNKNOWN", 0.0, None)


def extract_entities(text: str) -> ExtractedEntities:
    """Performs intent classification, customer identification, description, and date detection."""
    intent, confidence, matched_token = classify_intent(text)
    customer_name = extract_customer_name(text)
    date_ref = extract_date_reference(text)
    description = extract_description(text, intent, customer_name)

    return ExtractedEntities(
        intent=intent,
        customer_name=customer_name,
        description=description,
        date_reference=date_ref,
        confidence=confidence,
        intent_matched_token=matched_token
    )

"""Multilingual Number and Money Extraction Engine for VyapaarVoice.

Extracts amounts and monetary expressions across:
- Standard digits and abbreviations ("500", "1.5 thousand", "2k", "₹500", "500 rupees")
- Kannada script and Kanglish words ("ಐದು ನೂರು", "ondu saavira", "eradu saavira")
- Hindi words ("paanch sau", "do hazaar", "ek hazaar paanch sau")
- English words ("five hundred", "two thousand", "one thousand five hundred")
- Explicit speech corrections ("No, not 500, 700", "500 alla 700", "500 nahi 700")

Calculates integer paise amounts and detects ambiguous/unclarified multiple amounts.
"""

import re
import string
from typing import Dict, List, Optional, Tuple, NamedTuple

from app.nlp.normalizer import normalize_script_digits

PUNCT_CHARS = string.punctuation + '।॥—–…“”‘’'

# Base single units
BASE_NUMBERS: Dict[str, float] = {
    # English
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,

    # Kannada Script
    "ಸೊನ್ನೆ": 0, "ಒಂದು": 1, "ಎರಡು": 2, "ಮೂರು": 3, "ನಾಲ್ಕು": 4, "ಐದು": 5,
    "ಆರು": 6, "ಏಳು": 7, "ಎಂಟು": 8, "ಒಂಬತ್ತು": 9, "ಹತ್ತು": 10,
    "ಹನ್ನೊಂದು": 11, "ಹನ್ನೆರಡು": 12, "ಹದಿಮೂರು": 13, "ಹದಿನಾಲ್ಕು": 14, "ಹದಿನೈದು": 15,
    "ಹದಿನಾರು": 16, "ಹದಿನೇಳು": 17, "ಹದಿನೆಂಟು": 18, "ಹತ್ತೊಂಬತ್ತು": 19,
    "ಇಪ್ಪತ್ತು": 20, "ಮೂವತ್ತು": 30, "ನಲವತ್ತು": 40, "ಐವತ್ತು": 50,
    "ಅರವತ್ತು": 60, "ಎಪ್ಪತ್ತು": 70, "ಎಂಬತ್ತು": 80, "ತೊಂಬತ್ತು": 90,

    # Kanglish Transliterations
    "sonne": 0, "ondu": 1, "eradu": 2, "yeradu": 2, "mooru": 3, "muru": 3,
    "naalku": 4, "nalku": 4, "aidu": 5, "aydu": 5, "aaru": 6, "aru": 6,
    "elu": 7, "yelu": 7, "entu": 8, "yentu": 8, "ombattu": 9, "ombathu": 9,
    "hathu": 10, "hattu": 10, "hannondu": 11, "hanneradu": 12, "hadimooru": 13,
    "hadinaalku": 14, "hadinaidu": 15, "hadinaaru": 16, "hadinelu": 17,
    "hadinentu": 18, "hathombattu": 19,
    "ippattu": 20, "ippathu": 20, "muvvattu": 30, "muvvathu": 30,
    "nalvattu": 40, "nalvathu": 40, "aivattu": 50, "ayvattu": 50, "aivathu": 50,
    "aravattu": 60, "aravathu": 60, "eppattu": 70, "eppathu": 70,
    "enbattu": 80, "enbathu": 80, "tombattu": 90, "tombathu": 90,

    # Hindi Words
    "shunya": 0, "ek": 1, "do": 2, "teen": 3, "chaar": 4, "char": 4,
    "paanch": 5, "panch": 5, "chhe": 6, "che": 6, "saat": 7, "aath": 8,
    "ath": 8, "nau": 9, "das": 10, "gyarah": 11, "barah": 12, "terah": 13,
    "chaudah": 14, "pandrah": 15, "solah": 16, "satrah": 17, "atharah": 18,
    "unnis": 19, "bees": 20, "tees": 30, "chalis": 40, "chaalis": 40,
    "pachas": 50, "pachaas": 50, "saath": 60, "sattar": 70, "assi": 80, "nabbe": 90,

    # Hindi Script
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "छह": 6,
    "सात": 7, "आठ": 8, "नौ": 9, "दस": 10, "बीस": 20, "तीस": 30,
    "चालीस": 40, "पचास": 50, "साठ": 60, "सत्तर": 70, "अस्सी": 80, "नब्बे": 90,
}

# Multipliers
MULTIPLIERS: Dict[str, float] = {
    "hundred": 100, "nooru": 100, "nuru": 100, "ನೂರು": 100,
    "sau": 100, "सौ": 100,
    "thousand": 1000, "saavira": 1000, "savira": 1000, "ಸಾವಿರ": 1000,
    "hazaar": 1000, "hazar": 1000, "हजार": 1000, "हज़ार": 1000,
    "k": 1000,
    "lakh": 100000, "laksha": 100000, "ಲಕ್ಷ": 100000, "लाख": 100000
}

# Fractions
FRACTIONS: Dict[str, float] = {
    "ardha": 0.5, "aadha": 0.5, "half": 0.5, "ಅರ್ಧ": 0.5, "आधा": 0.5,
    "kaalu": 0.25, "paav": 0.25, "quarter": 0.25, "ಕಾಲು": 0.25, "पाव": 0.25,
    "mukkaalu": 0.75, "paun": 0.75, "ಮುಕ್ಕಾಲು": 0.75, "पौने": 0.75
}

CURRENCY_WORDS = {
    "rupees", "rupee", "rs", "inr", "rupai", "rupayi", "rupaya", "roopayi", "roopaye", "rupaye",
    "ರೂಪಾಯಿ", "ರೂ", "ರೊಕ್ಕ", "रुपये", "रुपया", "रु"
}


class AmountExtractionResult(NamedTuple):
    amount: Optional[float]
    amount_paise: Optional[int]
    is_ambiguous: bool
    ambiguity_reason: Optional[str]
    has_correction: bool
    corrected_from: Optional[float]
    raw_amount_tokens: List[str]


def detect_correction(text: str) -> Optional[Tuple[float, float]]:
    """Detects spoken corrections like 'No, not 500, 700' or '500 alla 700' or '500 nahi 700'.

    Returns (old_amount, new_amount) if a clear correction pattern is matched, else None.
    """
    text_normalized = normalize_script_digits(text)

    # Pattern 1 (English style): (no ,)? (not) [amt1] (, | it is | but | instead of) [amt2]
    # Note: Requires clear delimiter between number 1 and number 2 so digits are not split artificially
    p1 = re.search(
        r'(?:no\s*,\s*)?(?:not|it\'?s\s+not)\s*(?:₹|rs\.?|rupees|rupayi)?\s*(\d+(?:\.\d+)?)\s*(?:,\s*|\s+it\s+is\s+|\s+but\s+|\s+adalla\s+|\s+instead\s+of\s+)\s*(?:₹|rs\.?|rupees|rupayi)?\s*(\d+(?:\.\d+)?)\b',
        text_normalized,
        re.IGNORECASE
    )
    if p1:
        old_val = float(p1.group(1))
        new_val = float(p1.group(2))
        return (old_val, new_val)

    # Pattern 2 (Kanglish / Hindi / Kannada style): [amt1] (alla | beda | nahi | nahin | mat) ,? [amt2]
    p2 = re.search(
        r'(\d+(?:\.\d+)?)\s*(?:₹|rs\.?|rupees|rupayi)?\s*(?:alla|beda|nahi|nahin|mat)\s*,?\s*(?:₹|rs\.?|rupees|rupayi)?\s*(\d+(?:\.\d+)?)\b',
        text_normalized,
        re.IGNORECASE
    )
    if p2:
        old_val = float(p2.group(1))
        new_val = float(p2.group(2))
        return (old_val, new_val)

    return None


def convert_word_sequence_to_number(tokens: List[str]) -> Optional[float]:
    """Converts a phrase of number words (e.g., ['five', 'hundred'], ['paanch', 'sau'], ['ondu', 'saavira']) to a float."""
    if not tokens:
        return None

    total = 0.0
    current = 0.0
    has_number = False

    for token in tokens:
        token_clean = token.strip(PUNCT_CHARS).lower()

        if token_clean in BASE_NUMBERS:
            current += BASE_NUMBERS[token_clean]
            has_number = True
        elif token_clean in FRACTIONS:
            current += FRACTIONS[token_clean]
            has_number = True
        elif token_clean in MULTIPLIERS:
            mult = MULTIPLIERS[token_clean]
            if current == 0.0:
                current = 1.0  # e.g. "nooru" alone means 100, "saavira" alone means 1000
            current *= mult
            total += current
            current = 0.0
            has_number = True
        else:
            return None  # Unrecognized word breaks sequence

    total += current
    return total if has_number else None


def extract_amounts(text: str) -> AmountExtractionResult:
    """Extracts monetary amount from text, handling verbal words, abbreviations, and corrections.

    Returns AmountExtractionResult with amount in float & integer paise, plus ambiguity flags.
    """
    if not text:
        return AmountExtractionResult(None, None, False, "Empty transcript", False, None, [])

    # Check for explicit correction first
    correction = detect_correction(text)
    if correction:
        old_amount, new_amount = correction
        paise = int(round(new_amount * 100))
        return AmountExtractionResult(
            amount=new_amount,
            amount_paise=paise,
            is_ambiguous=False,
            ambiguity_reason=None,
            has_correction=True,
            corrected_from=old_amount,
            raw_amount_tokens=[str(new_amount)]
        )

    normalized_text = normalize_script_digits(text)
    found_amounts: List[float] = []
    raw_tokens: List[str] = []

    # 1. Look for multiplier expressions like "1.5 thousand", "2 thousand", "2k", "1.5k"
    multiplier_pattern = re.compile(
        r'(\d+(?:\.\d+)?)\s*(thousand|saavira|savira|hazaar|hazar|k|lakh|laksha|sau|nooru|ಸಾವಿರ|ನೂರು|हजार|सौ)\b',
        re.IGNORECASE
    )
    for m in multiplier_pattern.finditer(normalized_text):
        num_part = float(m.group(1))
        unit_part = m.group(2).lower()
        multiplier = MULTIPLIERS.get(unit_part, 1.0)
        calculated = num_part * multiplier
        found_amounts.append(calculated)
        raw_tokens.append(m.group(0))

    # Mask matched multiplier expressions to avoid duplicate extraction
    masked_text = multiplier_pattern.sub(' ', normalized_text)

    # 2. Look for standard digit amounts (with optional currency symbols)
    # e.g. "₹500", "500", "500.50", "Rs 500"
    digit_pattern = re.compile(r'(?:₹|rs\.?|inr)?\s*(\b\d+(?:\.\d{1,2})?\b)(?:\s*(?:rupees|rupayi|rupaya|roopayi|rs|₹))?', re.IGNORECASE)
    for m in digit_pattern.finditer(masked_text):
        val_str = m.group(1)
        val = float(val_str)
        # Avoid phone numbers or pincodes (e.g. >= 1000000 or 10 digits)
        if len(val_str) >= 6 and val > 99999:
            continue
        found_amounts.append(val)
        raw_tokens.append(m.group(0).strip())

    # 3. Check for spoken number words in Kannada, Hindi, or English
    words = masked_text.split()
    i = 0
    while i < len(words):
        # Look ahead for sequences of number words
        seq = []
        j = i
        while j < len(words):
            w = words[j].strip(PUNCT_CHARS).lower()
            if w in BASE_NUMBERS or w in MULTIPLIERS or w in FRACTIONS:
                seq.append(w)
                j += 1
            else:
                break

        if seq:
            parsed_val = convert_word_sequence_to_number(seq)
            if parsed_val is not None and parsed_val > 0:
                found_amounts.append(parsed_val)
                raw_tokens.append(" ".join(seq))
            i = j
        else:
            i += 1

    # Remove exact duplicate extractions (e.g. if digit regex matched the same value twice)
    unique_amounts = list(dict.fromkeys(found_amounts))

    if not unique_amounts:
        return AmountExtractionResult(
            amount=None,
            amount_paise=None,
            is_ambiguous=False,
            ambiguity_reason="Missing transaction amount",
            has_correction=False,
            corrected_from=None,
            raw_amount_tokens=[]
        )

    if len(unique_amounts) == 1:
        amt = unique_amounts[0]
        paise = int(round(amt * 100))
        return AmountExtractionResult(
            amount=amt,
            amount_paise=paise,
            is_ambiguous=False,
            ambiguity_reason=None,
            has_correction=False,
            corrected_from=None,
            raw_amount_tokens=raw_tokens
        )

    # More than 1 distinct amount found without correction
    ambiguity_msg = f"Multiple amounts detected ({', '.join(str(a) for a in unique_amounts)}). Please clarify which amount is correct."
    return AmountExtractionResult(
        amount=None,
        amount_paise=None,
        is_ambiguous=True,
        ambiguity_reason=ambiguity_msg,
        has_correction=False,
        corrected_from=None,
        raw_amount_tokens=raw_tokens
    )

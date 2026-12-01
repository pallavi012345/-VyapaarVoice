"""Kanglish & Multilingual Vocabulary Normalizer for VyapaarVoice.

Provides configurable dictionaries mapping regional spelling variations and colloquialisms
in Kannada, Kanglish, Hindi, and Indian English to canonical semantic tokens.
"""

import re
import string
from typing import Dict, List, Optional, Tuple

PUNCT_CHARS = string.punctuation + '।॥—–…“”‘’'

# Kannada and Devanagari Unicode Digit Mappings
KANNADA_DIGITS = {
    '೦': '0', '೧': '1', '೨': '2', '೩': '3', '೪': '4',
    '೫': '5', '೬': '6', '೭': '7', '೮': '8', '೯': '9'
}

DEVANAGARI_DIGITS = {
    '०': '0', '१': '1', '२': '2', '३': '3', '४': '4',
    '५': '5', '६': '6', '७': '7', '८': '8', '९': '9'
}

# Configurable Dictionary for Date references
DATE_MAPPINGS = {
    "today": [
        "today", "ivattu", "eevalu", "eewattu", "eevattu", "yivattu", "ivatta", "ee dina",
        "ಇವತ್ತು", "ಇವತ್ತಿನ", "ಈ ದಿನ",
        "aaj", "aajka", "aaj ki", "आज"
    ],
    "yesterday": [
        "yesterday", "ninne", "ninna", "hinde",
        "ನಿನ್ನೆ", "ನಿನ್ನೆಯ",
        "kal", "beeta kal", "kal ka", "कल"
    ],
    "tomorrow": [
        "tomorrow", "naale", "nale",
        "ನಾಳೆ", "ನಾಳೆಯ",
        "kal", "aane wala kal", "कल"
    ]
}

# Configurable Dictionary for Intent Verbs & Synonyms
INTENT_SYNONYMS = {
    "CREDIT_GIVEN": [
        # Kanglish / Kannada
        "udhari kotte", "udhari kottidini", "udhari kodi", "udhari kotvi", "udhari bariyiri",
        "udhari bariri", "udhari hakiri", "udhari kottru", "udhari kotru", "udhari kottidda",
        "udhar kotte", "udhar kodi", "udhari", "udhar", "udhri",
        "khateyalli bariyiri", "khatege hakiri", "khata bariyiri",
        "ಉಧಾರಿ ಕೊಟ್ಟೆ", "ಉಧಾರಿ ಕೊಡಿ", "ಉಧಾರಿ ಬರೆಯಿರಿ", "ಖಾತೆಗೆ ಹಾಕಿ", "ಸಾಲ ಕೊಟ್ಟೆ", "ಉಧಾರಿ",
        # Hindi / Hinglish
        "udhaar diya", "udhaar do", "udhar diya", "udhar do", "khata me likho", "baaki likho",
        "उधार दिया", "उधार दो", "खाता में लिखो", "उधार",
        # English
        "gave credit", "give credit", "credit given", "credit to", "put on credit", "lend"
    ],
    "REPAYMENT": [
        # Kanglish / Kannada
        "paid back", "wapas kotte", "wapas kotru", "wapas kottru", "wapas bandide", "wapas kottidini",
        "jama aaytu", "jama aaythu", "jama aithu", "jama madidare", "jama kottru", "jama aagi",
        "settle madidare", "baki kottru", "udhari settle", "rokka wapas",
        "ವಾಪಸ್ ಕೊಟ್ಟರು", "ವಾಪಸ್ ಬಂತು", "ಜಮಾ ಆಯ್ತು", "ಜಮಾ ಮಾಡಿದರು", "ವಾಪಸ್ ಕೊಟ್ಟೆ", "ಜಮಾ",
        # Hindi / Hinglish
        "vapas diya", "vapas mila", "wapas diya", "chukta kiya", "paisa diya", "paisa wapas",
        "वापस दिया", "वापस मिला", "जमा किया", "हिसाब चुकता",
        # English
        "paid back", "repaid", "repayment", "cleared debt", "cleared credit", "settled balance", "returned money"
    ],
    "EXPENSE": [
        # Kanglish / Kannada
        "kharchu", "karchu", "kharcha", "karcha", "kharch aaytu", "kharch aaythu",
        "bill kotte", "vyaya", "bill kotvi", "spent",
        "ಖರ್ಚು", "ಖರ್ಚು ಆಯ್ತು", "ವೆಚ್ಚ", "ಬಿಲ್ ಕೊಟ್ಟೆ",
        # Hindi / Hinglish
        "kharch hua", "kharcha hua", "kharch kiya", "kharcha kiya", "kharcha", "kharch",
        "खर्च हुआ", "खर्चा हुआ", "खर्च किया", "खर्चा",
        # English
        "expense", "spent", "shop expense", "personal expense", "paid bill", "bill payment"
    ],
    "SALE": [
        # Kanglish / Kannada
        "sale aaytu", "sale aaythu", "sale aithu", "sale aythu", "sale aagi", "sale aagide",
        "marata aaytu", "marata aaythu", "marata", "maridini", "maride", "sale madide",
        "ಮಾರಾಟ ಆಯ್ತು", "ಮಾರಾಟ", "ಮಾರಿದೆ", "ಸೇಲ್ ಆಯ್ತು", "ಸೇಲ್",
        # Hindi / Hinglish
        "bikri hui", "bikri hua", "becha", "bikri", "sale hua", "bik gaya",
        "बिक्री हुई", "बिक्री हुआ", "बेचा", "बिक्री",
        # English
        "sale", "sales", "sold", "recorded sale", "cash sale"
    ]
}

# Common Kirana Item Canonical Names and Aliases
ITEM_ALIASES: Dict[str, List[str]] = {
    "Nandini Milk": ["nandini milk", "nandini haalu", "haalu packet", "haalu", "milk", "doodh", "ಹಾಲು", "ನಂದಿನಿ"],
    "Sugar": ["sugar", "sakkare", "cheeni", "chini", "ಸಕ್ಕರೆ", "चीनी"],
    "Rice": ["rice", "akki", "chawal", "sona masoori", "ಅಕ್ಕಿ", "चावल"],
    "Toor Dal": ["toor dal", "thogari bele", "togari bele", "bele", "dal", "arhar", "ತೊಗರಿ ಬೇಳೆ", "ದಾಲ್"],
    "Tea Powder": ["tea powder", "chaha pudi", "chai patti", "tea", "chaha", "chai", "ಚಹಾ ಪುಡಿ", "ಚಹಾ", "ಚಾಯ್"],
    "Cooking Oil": ["cooking oil", "aduge enne", "enne", "tel", "oil", "ಅಡುಗೆ ಎಣ್ಣೆ", "ಎಣ್ಣೆ", "तेल"],
    "Biscuits": ["biscuit", "biscuits", "biskettu", "marie", "parle", "ಬಿಸ್ಕತ್ತು", "बिस्कुट"],
    "Soap": ["soap", "sopu", "sabun", "lifebuoy", "ಸೋಪು", "ಸಾಬೂನು", "साबुन"]
}


def normalize_script_digits(text: str) -> str:
    """Converts Kannada and Devanagari script numeral characters to standard ASCII digits."""
    for kn_char, asc_char in KANNADA_DIGITS.items():
        text = text.replace(kn_char, asc_char)
    for dev_char, asc_char in DEVANAGARI_DIGITS.items():
        text = text.replace(dev_char, asc_char)
    return text


def detect_language(text: str) -> str:
    """Detects primary language/dialect of the transcript.

    Returns one of: 'kn' (Kannada), 'hi' (Hindi), 'kanglish' (Kanglish), 'en-IN' (Indian English).
    """
    if re.search(r'[\u0C80-\u0CFF]', text):
        return "kn"
    if re.search(r'[\u0900-\u097F]', text):
        return "hi"

    # Distinctive Kanglish markers
    kanglish_markers = [
        "ivattu", "ninne", "naale", "aaytu", "aaythu", "aithu", "kotte", "kottru", "kotru",
        "kodidini", "kodi", "bandide", "bariyiri", "kharchu", "karchu", "udhari", "baki",
        "baaki", "haalu", "sakkare", "akki", "bele", "enne", "ge", "inda", "alla", "beda", "illa"
    ]
    tokens = [w.strip(PUNCT_CHARS).lower() for w in text.split()]
    for marker in kanglish_markers:
        if marker in tokens:
            return "kanglish"

    # Distinctive Hindi / Hinglish markers
    hinglish_markers = [
        "aaj", "kal", "diya", "liya", "hua", "hui", "kharcha", "kharch", "udhaar",
        "bikri", "becha", "ko", "ka", "ki", "ke", "ne", "aur", "rupaye", "chahiye"
    ]
    for marker in hinglish_markers:
        if marker in tokens:
            return "hi"

    return "en-IN"


def extract_date_reference(text: str) -> Optional[str]:
    """Identifies date references (today, yesterday, tomorrow) across languages."""
    text_lower = text.lower()
    sep_start = r'(?:^|\s|[.,!?;:])'
    sep_end = r'(?:$|\s|[.,!?;:])'

    for canonical_date, variants in DATE_MAPPINGS.items():
        for variant in variants:
            pattern = sep_start + re.escape(variant) + sep_end
            if re.search(pattern, text_lower):
                return canonical_date
    return None


def match_item_in_text(text: str) -> Optional[str]:
    """Finds matching inventory/kirana item from aliases dictionary."""
    text_lower = text.lower()
    sep_start = r'(?:^|\s|[.,!?;:])'
    sep_end = r'(?:$|\s|[.,!?;:])'

    for canonical_item, aliases in ITEM_ALIASES.items():
        for alias in aliases:
            pattern = sep_start + re.escape(alias) + sep_end
            if re.search(pattern, text_lower):
                return canonical_item
    return None

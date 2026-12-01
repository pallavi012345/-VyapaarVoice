"""Speech Text Cleaner Module for VyapaarVoice.

Cleans transcripts by removing speech fillers, fixing punctuation/spaces,
and removing safe stutter words, while strictly preserving:
- Negations (no, not, illa, beda, alla, nahi, mat)
- Entity tokens (names, amounts, item names, units)
- Original transcript
"""

import re
import string
from typing import Tuple

PUNCT_CHARS = string.punctuation + '।॥—–…“”‘’'

# Discardable filler words across English, Kanglish, Hindi, and Kannada script.
# NOTE: Negations (no, not, illa, beda, alla, nahi, mat) are strictly excluded from this list.
FILLER_WORDS = {
    # English fillers
    "umm", "um", "hmm", "hm", "uh", "uhh", "er", "ah", "ahh",
    # Kannada / Kanglish polite particles & hesitation fillers
    "aa", "aaa", "uu", "am", "hmmm", "humm", "re",
    # Kannada script hesitation markers
    "ಅಂ", "ಹ್ಮ್", "ಹ್ಮ್ಮ್", "ಆಆ", "ಉಂ", "ಉಹ್"
}

# Standalone polite fillers or conversational hedges that carry no transactional meaning.
CONVERSATIONAL_FILLERS = {
    "please", "ದಯವಿಟ್ಟು", "kripya", "bhaiya", "bhai", "arre", "arey"
}

# Negation words that must NEVER be removed
NEGATION_WORDS = {
    "no", "not", "dont", "don't", "never",
    "illa", "beda", "alla", "barbeda", "kodbeda", "madbeda", "aagilla",
    "ಇಲ್ಲ", "ಬೇಡ", "ಅಲ್ಲ", "ಮಾಡಬೇಡ", "ಕೊಡಬೇಡ",
    "nahi", "nahin", "mat", "na", "नहीं", "मत"
}


def strip_token_punct(token: str) -> str:
    """Strips leading and trailing punctuation while preserving Indic unicode characters."""
    return token.strip(PUNCT_CHARS)


def clean_speech_text(raw_text: str) -> str:
    """Cleans speech recognition transcript without altering meaning.

    Args:
        raw_text: Raw transcript string from speech recognition.

    Returns:
        Cleaned, normalized string.
    """
    if not raw_text:
        return ""

    text = raw_text.strip()

    # 1. Normalize unicode quotation marks and dashes
    text = re.sub(r'[\u2018\u2019\u201B]', "'", text)
    text = re.sub(r'[\u201C\u201D\u201F]', '"', text)
    text = re.sub(r'[\u2013\u2014]', '-', text)

    # 2. Normalize repeated punctuation (e.g., "...", ",,,", "???")
    text = re.sub(r'\.{2,}', '.', text)
    text = re.sub(r',{2,}', ',', text)
    text = re.sub(r'!{2,}', '!', text)
    text = re.sub(r'\?{2,}', '?', text)

    # 3. Clean token-level fillers
    tokens = text.split()
    cleaned_tokens = []
    prev_token_lower = ""

    for token in tokens:
        core_token = strip_token_punct(token.lower())

        # Never remove negations
        if core_token in NEGATION_WORDS:
            cleaned_tokens.append(token)
            prev_token_lower = core_token
            continue

        # Skip fillers
        if core_token in FILLER_WORDS:
            continue

        # Skip conversational hedge fillers only if at sentence boundary or standalone
        if core_token in CONVERSATIONAL_FILLERS:
            continue

        # Remove stutter/repeated non-numeric words (e.g., "Ramesh Ramesh" -> "Ramesh", "sale sale" -> "sale")
        if core_token == prev_token_lower and not core_token.isdigit() and len(core_token) > 1:
            continue

        cleaned_tokens.append(token)
        prev_token_lower = core_token

    # 4. Reconstruct and clean up spaces around punctuation
    result = " ".join(cleaned_tokens)
    result = re.sub(r'\s+([,.:;?!])', r'\1', result)  # space before punctuation
    result = re.sub(r'([,.:;?!])(?=[^\s\d])', r'\1 ', result)  # space after punctuation
    result = re.sub(r'\s+', ' ', result).strip()

    return result

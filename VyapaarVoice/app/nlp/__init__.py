"""VyapaarVoice NLP & Speech Processing Engine.

Coordinates speech cleaning, Kanglish & dialect normalization,
multilingual number parsing, business intent classification, and safety validation.
"""

from typing import Any, Dict

from app.nlp.cleaner import clean_speech_text
from app.nlp.normalizer import detect_language
from app.nlp.number_parser import extract_amounts
from app.nlp.intent_extractor import extract_entities
from app.nlp.validator import validate_transaction_extraction


def process_speech(raw_transcript: str) -> Dict[str, Any]:
    """Processes a raw merchant voice transcript through the complete NLP pipeline.

    Args:
        raw_transcript: Spoken text from browser speech recognition.

    Returns:
        Structured dictionary containing cleaned text, detected language,
        extracted intent, amount, customer name, date reference, confidence score,
        and validation/clarification flags.
    """
    if not raw_transcript or not raw_transcript.strip():
        return {
            "original_transcript": raw_transcript or "",
            "cleaned_transcript": "",
            "language_detected": "unknown",
            "intent": "UNKNOWN",
            "amount": None,
            "amount_paise": None,
            "customer_name": None,
            "description": "",
            "date_reference": None,
            "confidence": 0.0,
            "needs_clarification": True,
            "clarification_reason": "No speech transcript received.",
            "has_correction": False,
            "corrected_from": None,
            "is_valid": False
        }

    # Step 1: Speech Cleaning (removes fillers, preserves negations & names)
    cleaned_transcript = clean_speech_text(raw_transcript)

    # Step 2: Language & Dialect Detection
    language_detected = detect_language(cleaned_transcript)

    # Step 3: Number and Amount Extraction (handles digits, words, multipliers, corrections)
    amount_result = extract_amounts(cleaned_transcript)

    # Step 4: Business Intent & Entity Extraction (intent, customer, description, date)
    entities = extract_entities(cleaned_transcript)

    # Step 5: Safety Validation & Clarification Guardrails
    validation = validate_transaction_extraction(
        text=cleaned_transcript,
        intent=entities.intent,
        amount=amount_result.amount,
        customer_name=entities.customer_name,
        is_ambiguous_amount=amount_result.is_ambiguous,
        ambiguity_reason=amount_result.ambiguity_reason,
        has_correction=amount_result.has_correction
    )

    # Step 6: Assemble final result
    return {
        "original_transcript": raw_transcript,
        "cleaned_transcript": cleaned_transcript,
        "language_detected": language_detected,
        "intent": entities.intent,
        "amount": amount_result.amount,
        "amount_paise": amount_result.amount_paise,
        "customer_name": entities.customer_name,
        "description": entities.description,
        "date_reference": entities.date_reference,
        "confidence": entities.confidence if validation.is_valid else max(0.2, entities.confidence * 0.5),
        "needs_clarification": validation.needs_clarification,
        "clarification_reason": validation.clarification_reason,
        "has_correction": amount_result.has_correction,
        "corrected_from": amount_result.corrected_from,
        "is_valid": validation.is_valid
    }

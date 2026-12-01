"""Validation and Clarification Logic Module for VyapaarVoice.

Enforces zero-guessing financial safety rules:
- Amount must be explicitly present and > 0
- Credit and Repayment transactions MUST have a verified customer name
- Ambiguous multiple amounts must be flagged for clarification
- General negations/cancellations (e.g., 'don't record', 'madbeda', 'cancel') must halt execution
- Unknown intents must require user clarification
"""

import re
from typing import Optional, Tuple, NamedTuple

CANCELLATION_PATTERNS = [
    r'\b(?:don\'?t\s+record|do\s+not\s+record|cancel|stop)\b',
    r'\b(?:madbeda|barbeda|kodbeda|beda|ಬೇಡ|ಮಾಡಬೇಡ|ಬರೆಯಬೇಡ)\b',
    r'\b(?:mat\s+likho|mat\s+karo|nahi\s+likhna|नहीं\s+लिखना|मत\s+लिखो)\b',
    r'\b(?:cancle|discard)\b'
]


class ValidationResult(NamedTuple):
    is_valid: bool
    needs_clarification: bool
    clarification_reason: Optional[str]


def validate_transaction_extraction(
    text: str,
    intent: str,
    amount: Optional[float],
    customer_name: Optional[str],
    is_ambiguous_amount: bool,
    ambiguity_reason: Optional[str],
    has_correction: bool
) -> ValidationResult:
    """Validates extracted transaction details against merchant safety guardrails.

    Returns ValidationResult with validation status and specific clarification message.
    """
    text_lower = text.lower()

    # Rule 1: Negation / Cancellation check (unless it's part of a resolved correction like "not 500, 700")
    if not has_correction:
        for pattern in CANCELLATION_PATTERNS:
            if re.search(pattern, text_lower):
                return ValidationResult(
                    is_valid=False,
                    needs_clarification=True,
                    clarification_reason="Transaction contains a cancellation or negation command. Operation paused."
                )

    # Rule 2: Multiple ambiguous amounts
    if is_ambiguous_amount:
        return ValidationResult(
            is_valid=False,
            needs_clarification=True,
            clarification_reason=ambiguity_reason or "Multiple amounts detected. Please clarify which amount to record."
        )

    # Rule 3: Missing amount
    if amount is None:
        return ValidationResult(
            is_valid=False,
            needs_clarification=True,
            clarification_reason="Missing transaction amount. Please specify the amount in rupees."
        )

    # Rule 4: Non-positive amount
    if amount <= 0:
        return ValidationResult(
            is_valid=False,
            needs_clarification=True,
            clarification_reason="Transaction amount must be greater than zero."
        )

    # Rule 5: Unknown intent
    if intent == "UNKNOWN":
        return ValidationResult(
            is_valid=False,
            needs_clarification=True,
            clarification_reason="Could not determine transaction type. Please specify if this is a Sale, Expense, Credit given, or Repayment."
        )

    # Rule 6: Mandatory customer name for CREDIT_GIVEN or REPAYMENT
    if intent in ("CREDIT_GIVEN", "REPAYMENT") and not customer_name:
        action_word = "credit" if intent == "CREDIT_GIVEN" else "repayment"
        return ValidationResult(
            is_valid=False,
            needs_clarification=True,
            clarification_reason=f"Customer name is mandatory for {action_word} transactions. Please provide the customer name."
        )

    # All validations passed
    return ValidationResult(
        is_valid=True,
        needs_clarification=False,
        clarification_reason=None
    )

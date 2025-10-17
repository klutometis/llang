"""
Spec-First Payment Processor Implementation
Generated from: experiments/spec_first/specs/payment_processor.llang

This implementation follows the Lambda Lang specification exactly,
with all validations, error cases, transaction guarantees, and
side effects explicitly defined in the spec.

Key improvements over intuitive baseline:
1. All 12+8 error cases explicitly enumerated and handled
2. Idempotency checked FIRST (before any charges/refunds)
3. Explicit rollback logic when DB fails after API success
4. Email failure treated as non-critical (doesn't fail transaction)
5. Comprehensive logging at every step for audit trail
6. Atomic refund amount updates
7. Exact error messages from spec
8. Side effects in exact order specified
"""

import uuid
import re
from typing import Dict, Any, Optional
from datetime import datetime, UTC

from experiments.mock_dependencies import (
    MockPaymentGateway,
    MockDatabase,
    MockEmailService,
    MockLogger,
    CardDeclinedError,
    InsufficientFundsError,
    APITimeoutError,
    APIError,
    NetworkError,
    DatabaseError,
    is_valid_uuid,
    is_valid_email,
    is_valid_card_token,
)


# ============================================================================
# Custom Exceptions (as enumerated in spec)
# ============================================================================

class InvalidAmount(Exception):
    """Amount validation failed."""
    pass


class InvalidCurrency(Exception):
    """Currency validation failed."""
    pass


class InvalidCardToken(Exception):
    """Card token validation failed."""
    pass


class InvalidEmail(Exception):
    """Email validation failed."""
    pass


class InvalidIdempotencyKey(Exception):
    """Idempotency key validation failed."""
    pass


class InvalidDescription(Exception):
    """Description validation failed."""
    pass


class InvalidTransactionId(Exception):
    """Transaction ID validation failed."""
    pass


class TransactionNotFound(Exception):
    """Transaction not found in database."""
    pass


class RefundExceedsOriginal(Exception):
    """Refund amount exceeds remaining refundable amount."""
    pass


class InvalidReason(Exception):
    """Refund reason validation failed."""
    pass


# ============================================================================
# Process Payment (as specified in spec)
# ============================================================================

def process_payment(
    amount: int,
    currency: str,
    card_token: str,
    customer_email: str,
    idempotency_key: str,
    description: Optional[str] = None,
    gateway: Optional[MockPaymentGateway] = None,
    database: Optional[MockDatabase] = None,
    email: Optional[MockEmailService] = None,
    logger: Optional[MockLogger] = None,
) -> Dict[str, Any]:
    """
    Process a payment charge through an external payment gateway.
    
    Follows the specification in payment_processor.llang exactly:
    - All preconditions validated upfront
    - Idempotency checked before any charges
    - Transaction atomicity guaranteed (rollback on DB failure)
    - Email failures are non-critical
    - All operations logged for audit trail
    
    Args:
        amount: Amount in cents (min: 50, max: 10000000)
        currency: Currency code (USD, EUR, GBP)
        card_token: Payment token matching ^tok_[a-zA-Z0-9]{24}$
        customer_email: Valid email address
        idempotency_key: UUID format for duplicate detection
        description: Optional description (max 500 chars)
        gateway: Payment gateway (injected for testing)
        database: Database (injected for testing)
        email: Email service (injected for testing)
        logger: Logger (injected for testing)
        
    Returns:
        PaymentSuccess dict with transaction_id, amount, currency, status,
        payment_gateway_id, timestamp
        
    Raises:
        InvalidAmount: Amount < 50 or > 10000000
        InvalidCurrency: Not USD/EUR/GBP
        InvalidCardToken: Token doesn't match pattern
        InvalidEmail: Invalid email format
        InvalidIdempotencyKey: Not UUID format
        InvalidDescription: Length > 500
        CardDeclinedError: Card declined by issuer
        InsufficientFundsError: Insufficient funds
        APITimeoutError: Request timed out
        APIError: Payment gateway error
        NetworkError: Network connection failed
        DatabaseError: Database operation failed
    """
    # Inject default dependencies if not provided
    if gateway is None:
        gateway = MockPaymentGateway()
    if database is None:
        database = MockDatabase()
    if email is None:
        email = MockEmailService()
    if logger is None:
        logger = MockLogger()
    
    logger.info("Starting payment process", idempotency_key=idempotency_key)
    
    # ========================================================================
    # STEP 1: Validate all preconditions (as specified in spec)
    # ========================================================================
    
    # Validate amount (min: 50, max: 10000000)
    if amount < 50:
        logger.error("Amount validation failed: too low", amount=amount)
        raise InvalidAmount("Amount must be >= 50 cents")
    
    if amount > 10000000:
        logger.error("Amount validation failed: too high", amount=amount)
        raise InvalidAmount("Amount must be <= 10000000 cents")
    
    # Validate currency (must be USD, EUR, or GBP)
    if currency not in ["USD", "EUR", "GBP"]:
        logger.error("Currency validation failed", currency=currency)
        raise InvalidCurrency("Currency must be USD, EUR, or GBP")
    
    # Validate card token (pattern: ^tok_[a-zA-Z0-9]{24}$)
    if not is_valid_card_token(card_token):
        logger.error("Card token validation failed", token=card_token)
        raise InvalidCardToken("Invalid card token format")
    
    # Validate email
    if not is_valid_email(customer_email):
        logger.error("Email validation failed", email=customer_email)
        raise InvalidEmail("Invalid email format")
    
    # Validate idempotency key (must be UUID)
    if not is_valid_uuid(idempotency_key):
        logger.error("Idempotency key validation failed", key=idempotency_key)
        raise InvalidIdempotencyKey("Idempotency key must be UUID format")
    
    # Validate description (max 500 chars)
    if description is not None and len(description) > 500:
        logger.error("Description validation failed", length=len(description))
        raise InvalidDescription("Description must be <= 500 chars")
    
    logger.info("All validations passed")
    
    # ========================================================================
    # STEP 2: Check idempotency cache (BEFORE charging)
    # ========================================================================
    
    cached_result = database.check_idempotency(idempotency_key)
    if cached_result is not None:
        logger.info("Idempotency key found in cache, returning cached result")
        return cached_result
    
    # ========================================================================
    # STEP 3: Charge via payment gateway
    # ========================================================================
    
    try:
        logger.info("Calling payment gateway", amount=amount, currency=currency)
        charge = gateway.charge(
            amount=amount,
            currency=currency,
            token=card_token,
            description=description or ""
        )
        payment_gateway_id = charge["id"]
        logger.info("Payment gateway charge succeeded", charge_id=payment_gateway_id)
        
    except CardDeclinedError as e:
        logger.error("Card declined", error=str(e))
        raise
    
    except InsufficientFundsError as e:
        logger.error("Insufficient funds", error=str(e))
        raise
    
    except APITimeoutError as e:
        logger.error("API timeout", error=str(e))
        raise
    
    except APIError as e:
        logger.error("API error", error=str(e))
        raise
    
    except NetworkError as e:
        logger.error("Network error", error=str(e))
        raise
    
    # ========================================================================
    # STEP 4: Save transaction to database
    # ========================================================================
    
    transaction_id = str(uuid.uuid4())
    timestamp = datetime.now(UTC).isoformat()
    
    transaction_record = {
        "transaction_id": transaction_id,
        "amount": amount,
        "currency": currency,
        "status": "succeeded",
        "payment_gateway_id": payment_gateway_id,
        "customer_email": customer_email,
        "description": description,
        "refunded_amount": 0,  # Initialize for refund tracking
        "timestamp": timestamp,
    }
    
    try:
        logger.info("Saving transaction to database", transaction_id=transaction_id)
        database.save_transaction(transaction_record)
        logger.info("Transaction saved successfully")
        
    except DatabaseError as e:
        # CRITICAL: Payment succeeded but database failed
        # MUST attempt refund as per spec transaction guarantees
        logger.critical(
            "Database save failed after successful charge - attempting refund",
            transaction_id=transaction_id,
            charge_id=payment_gateway_id,
            error=str(e)
        )
        
        try:
            gateway.refund(payment_gateway_id, amount, reason="database_failure")
            logger.info("Emergency refund succeeded")
        except Exception as refund_error:
            logger.critical(
                "Emergency refund FAILED - manual intervention required",
                charge_id=payment_gateway_id,
                refund_error=str(refund_error)
            )
        
        raise DatabaseError("Failed to save transaction")
    
    # ========================================================================
    # STEP 5: Cache result for idempotency
    # ========================================================================
    
    result = {
        "transaction_id": transaction_id,
        "amount": amount,
        "currency": currency,
        "status": "succeeded",
        "payment_gateway_id": payment_gateway_id,
        "timestamp": timestamp,
    }
    
    try:
        database.cache_result(idempotency_key, result)
        logger.info("Result cached for idempotency")
    except DatabaseError as e:
        # Non-critical: transaction succeeded, just log warning
        logger.warning("Failed to cache result for idempotency", error=str(e))
    
    # ========================================================================
    # STEP 6: Send receipt email (non-critical)
    # ========================================================================
    
    email_sent = email.send_receipt(
        to=customer_email,
        transaction_id=transaction_id,
        amount=amount,
        currency=currency
    )
    
    if email_sent:
        logger.info("Receipt email sent successfully")
    else:
        # As per spec: email failure is non-critical, just log warning
        logger.warning("Failed to send receipt email - transaction still succeeded")
    
    # ========================================================================
    # STEP 7: Return success result
    # ========================================================================
    
    logger.info("Payment process completed successfully", transaction_id=transaction_id)
    return result


# ============================================================================
# Process Refund (as specified in spec)
# ============================================================================

def process_refund(
    transaction_id: str,
    amount: int,
    reason: str,
    idempotency_key: str,
    gateway: Optional[MockPaymentGateway] = None,
    database: Optional[MockDatabase] = None,
    email: Optional[MockEmailService] = None,
    logger: Optional[MockLogger] = None,
) -> Dict[str, Any]:
    """
    Process a refund for a previous transaction.
    
    Follows the specification in payment_processor.llang exactly:
    - All preconditions validated upfront
    - Idempotency checked before any refunds
    - Remaining refundable amount validated
    - Refunded amount updated atomically
    - All operations logged for audit trail
    
    Args:
        transaction_id: Original transaction UUID
        amount: Amount to refund in cents (must be > 0)
        reason: One of [duplicate, fraudulent, requested_by_customer]
        idempotency_key: UUID format for duplicate detection
        gateway: Payment gateway (injected for testing)
        database: Database (injected for testing)
        logger: Logger (injected for testing)
        
    Returns:
        RefundSuccess dict with refund_id, transaction_id, amount, status, timestamp
        
    Raises:
        InvalidTransactionId: Not UUID format
        TransactionNotFound: Transaction doesn't exist
        InvalidAmount: Amount <= 0
        RefundExceedsOriginal: Refund amount > remaining refundable
        InvalidReason: Not a valid enum value
        InvalidIdempotencyKey: Not UUID format
        APIError: Gateway refund failed
        DatabaseError: Database operation failed
    """
    # Inject default dependencies if not provided
    if gateway is None:
        gateway = MockPaymentGateway()
    if database is None:
        database = MockDatabase()
    if logger is None:
        logger = MockLogger()
    
    logger.info("Starting refund process", transaction_id=transaction_id, idempotency_key=idempotency_key)
    
    # ========================================================================
    # STEP 1: Validate all preconditions (as specified in spec)
    # ========================================================================
    
    # Validate transaction_id (must be UUID)
    if not is_valid_uuid(transaction_id):
        logger.error("Transaction ID validation failed", transaction_id=transaction_id)
        raise InvalidTransactionId("Transaction ID must be UUID format")
    
    # Validate amount (must be > 0)
    if amount <= 0:
        logger.error("Refund amount validation failed", amount=amount)
        raise InvalidAmount("Refund amount must be > 0")
    
    # Validate reason (must be in enum)
    valid_reasons = ["duplicate", "fraudulent", "requested_by_customer"]
    if reason not in valid_reasons:
        logger.error("Refund reason validation failed", reason=reason)
        raise InvalidReason(f"Reason must be one of {valid_reasons}")
    
    # Validate idempotency key (must be UUID)
    if not is_valid_uuid(idempotency_key):
        logger.error("Idempotency key validation failed", key=idempotency_key)
        raise InvalidIdempotencyKey("Idempotency key must be UUID format")
    
    logger.info("All validations passed")
    
    # ========================================================================
    # STEP 2: Check idempotency cache (BEFORE refunding)
    # ========================================================================
    
    cached_result = database.check_idempotency(idempotency_key)
    if cached_result is not None:
        logger.info("Idempotency key found in cache, returning cached result")
        return cached_result
    
    # ========================================================================
    # STEP 3: Lookup original transaction
    # ========================================================================
    
    transaction = database.get_transaction(transaction_id)
    
    if transaction is None:
        logger.error("Transaction not found", transaction_id=transaction_id)
        raise TransactionNotFound("Transaction not found")
    
    logger.info("Original transaction found", transaction=transaction)
    
    # ========================================================================
    # STEP 4: Validate refund amount doesn't exceed remaining
    # ========================================================================
    
    original_amount = transaction["amount"]
    already_refunded = transaction.get("refunded_amount", 0)
    remaining_refundable = original_amount - already_refunded
    
    if amount > remaining_refundable:
        logger.error(
            "Refund exceeds remaining refundable amount",
            requested=amount,
            remaining=remaining_refundable,
            original=original_amount,
            already_refunded=already_refunded
        )
        raise RefundExceedsOriginal("Refund amount exceeds remaining refundable amount")
    
    logger.info(
        "Refund amount validated",
        amount=amount,
        remaining=remaining_refundable
    )
    
    # ========================================================================
    # STEP 5: Process refund via payment gateway
    # ========================================================================
    
    payment_gateway_id = transaction["payment_gateway_id"]
    
    try:
        logger.info("Calling payment gateway for refund", charge_id=payment_gateway_id)
        refund_response = gateway.refund(
            charge_id=payment_gateway_id,
            amount=amount,
            reason=reason
        )
        logger.info("Payment gateway refund succeeded", refund_id=refund_response["id"])
        
    except APIError as e:
        logger.error("Refund API failed", error=str(e))
        raise
    
    # ========================================================================
    # STEP 6: Save refund record to database
    # ========================================================================
    
    refund_id = str(uuid.uuid4())
    timestamp = datetime.now(UTC).isoformat()
    
    refund_record = {
        "refund_id": refund_id,
        "transaction_id": transaction_id,
        "amount": amount,
        "reason": reason,
        "status": "succeeded",
        "timestamp": timestamp,
    }
    
    try:
        logger.info("Saving refund to database", refund_id=refund_id)
        database.save_refund(refund_record)
        logger.info("Refund saved successfully")
        
    except DatabaseError as e:
        # CRITICAL: Refund succeeded via API but database failed
        # Manual reconciliation required as per spec
        logger.critical(
            "Database save failed after successful refund - manual reconciliation needed",
            refund_id=refund_id,
            transaction_id=transaction_id,
            amount=amount,
            error=str(e)
        )
        raise DatabaseError("Failed to save refund")
    
    # ========================================================================
    # STEP 7: Update original transaction's refunded amount (ATOMIC)
    # ========================================================================
    
    try:
        logger.info(
            "Updating transaction refunded amount",
            transaction_id=transaction_id,
            increment=amount
        )
        database.update_transaction_refunded_amount(transaction_id, amount)
        logger.info("Transaction refunded amount updated")
        
    except DatabaseError as e:
        logger.critical(
            "Failed to update refunded amount - data inconsistency",
            refund_id=refund_id,
            transaction_id=transaction_id,
            error=str(e)
        )
        raise DatabaseError("Failed to save refund")
    
    # ========================================================================
    # STEP 8: Cache result for idempotency
    # ========================================================================
    
    result = {
        "refund_id": refund_id,
        "transaction_id": transaction_id,
        "amount": amount,
        "status": "succeeded",
        "timestamp": timestamp,
    }
    
    try:
        database.cache_result(idempotency_key, result)
        logger.info("Result cached for idempotency")
    except DatabaseError as e:
        # Non-critical: refund succeeded, just log warning
        logger.warning("Failed to cache result for idempotency", error=str(e))
    
    # ========================================================================
    # STEP 9: Return success result
    # ========================================================================
    
    logger.info("Refund process completed successfully", refund_id=refund_id)
    return result

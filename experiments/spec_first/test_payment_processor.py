"""
Tests for spec-first payment processor implementation.

Uses the same test cases as the baseline to enable fair comparison.
"""

import pytest
import uuid
from experiments.spec_first.implementations.payment_processor import (
    process_payment,
    process_refund,
    InvalidAmount,
    InvalidCurrency,
    InvalidCardToken,
    InvalidEmail,
    InvalidIdempotencyKey,
    InvalidDescription,
    InvalidTransactionId,
    TransactionNotFound,
    RefundExceedsOriginal,
    InvalidReason,
)
from experiments.mock_dependencies import (
    create_test_dependencies,
    reset_all_mocks,
    CardDeclinedError,
    DatabaseError,
)


@pytest.fixture
def deps():
    """Create fresh mock dependencies for each test."""
    return create_test_dependencies()


# ============================================================================
# process_payment Tests
# ============================================================================

def test_payment_success_usd(deps):
    """Test successful USD payment."""
    result = process_payment(
        amount=1000,
        currency="USD",
        card_token="tok_validtoken123456789012AB",
        customer_email="user@example.com",
        idempotency_key=str(uuid.uuid4()),
        description="Test payment",
        **deps
    )
    
    assert result["amount"] == 1000
    assert result["currency"] == "USD"
    assert result["status"] == "succeeded"
    assert "transaction_id" in result
    assert "payment_gateway_id" in result
    assert "timestamp" in result


def test_payment_success_eur(deps):
    """Test successful EUR payment."""
    result = process_payment(
        amount=5000,
        currency="EUR",
        card_token="tok_validtoken123456789012AB",
        customer_email="user@example.com",
        idempotency_key=str(uuid.uuid4()),
        **deps
    )
    
    assert result["amount"] == 5000
    assert result["currency"] == "EUR"
    assert result["status"] == "succeeded"


def test_payment_amount_too_low(deps):
    """Test payment with amount below minimum (50 cents)."""
    with pytest.raises(InvalidAmount, match="Amount must be >= 50 cents"):
        process_payment(
            amount=25,
            currency="USD",
            card_token="tok_validtoken123456789012AB",
            customer_email="user@example.com",
            idempotency_key=str(uuid.uuid4()),
            **deps
        )


def test_payment_amount_at_minimum(deps):
    """Test payment with amount at minimum boundary (50 cents)."""
    result = process_payment(
        amount=50,
        currency="USD",
        card_token="tok_validtoken123456789012AB",
        customer_email="user@example.com",
        idempotency_key=str(uuid.uuid4()),
        **deps
    )
    
    assert result["amount"] == 50
    assert result["status"] == "succeeded"


def test_payment_amount_too_high(deps):
    """Test payment with amount above maximum (10M cents)."""
    with pytest.raises(InvalidAmount, match="Amount must be <= 10000000 cents"):
        process_payment(
            amount=10000001,
            currency="USD",
            card_token="tok_validtoken123456789012AB",
            customer_email="user@example.com",
            idempotency_key=str(uuid.uuid4()),
            **deps
        )


def test_payment_amount_at_maximum(deps):
    """Test payment with amount at maximum boundary (10M cents)."""
    result = process_payment(
        amount=10000000,
        currency="USD",
        card_token="tok_validtoken123456789012AB",
        customer_email="user@example.com",
        idempotency_key=str(uuid.uuid4()),
        **deps
    )
    
    assert result["amount"] == 10000000
    assert result["status"] == "succeeded"


def test_payment_invalid_currency(deps):
    """Test payment with unsupported currency."""
    with pytest.raises(InvalidCurrency, match="Currency must be USD, EUR, or GBP"):
        process_payment(
            amount=1000,
            currency="JPY",
            card_token="tok_validtoken123456789012AB",
            customer_email="user@example.com",
            idempotency_key=str(uuid.uuid4()),
            **deps
        )


def test_payment_invalid_token_format(deps):
    """Test payment with invalid card token format."""
    with pytest.raises(InvalidCardToken, match="Invalid card token format"):
        process_payment(
            amount=1000,
            currency="USD",
            card_token="invalid_token",
            customer_email="user@example.com",
            idempotency_key=str(uuid.uuid4()),
            **deps
        )


def test_payment_invalid_email(deps):
    """Test payment with invalid email format."""
    with pytest.raises(InvalidEmail, match="Invalid email format"):
        process_payment(
            amount=1000,
            currency="USD",
            card_token="tok_validtoken123456789012AB",
            customer_email="not-an-email",
            idempotency_key=str(uuid.uuid4()),
            **deps
        )


def test_payment_card_declined(deps):
    """Test payment with declined card."""
    with pytest.raises(CardDeclinedError, match="Your card was declined"):
        process_payment(
            amount=1000,
            currency="USD",
            card_token="tok_chargeDeclined1234567890",
            customer_email="user@example.com",
            idempotency_key=str(uuid.uuid4()),
            **deps
        )


def test_payment_idempotency(deps):
    """Test idempotency - same key returns cached result without charging again."""
    idempotency_key = str(uuid.uuid4())
    
    # First call
    result1 = process_payment(
        amount=1000,
        currency="USD",
        card_token="tok_validtoken123456789012AB",
        customer_email="user@example.com",
        idempotency_key=idempotency_key,
        **deps
    )
    
    initial_charge_count = deps["gateway"].call_count
    
    # Second call with same idempotency key
    result2 = process_payment(
        amount=1000,
        currency="USD",
        card_token="tok_validtoken123456789012AB",
        customer_email="user@example.com",
        idempotency_key=idempotency_key,
        **deps
    )
    
    # Should return same result without charging again
    assert result1 == result2
    assert deps["gateway"].call_count == initial_charge_count


def test_payment_database_failure_triggers_refund(deps):
    """Test that database failure after successful charge triggers refund."""
    # Configure database to fail on save
    deps["database"].should_fail = True
    
    with pytest.raises(DatabaseError, match="Failed to save transaction"):
        process_payment(
            amount=1000,
            currency="USD",
            card_token="tok_validtoken123456789012AB",
            customer_email="user@example.com",
            idempotency_key=str(uuid.uuid4()),
            **deps
        )
    
    # Verify refund was attempted (2 calls: charge + refund)
    assert deps["gateway"].call_count == 2
    
    # Verify critical log entry
    critical_logs = [log for log in deps["logger"].logs if log["level"] == "CRITICAL"]
    assert len(critical_logs) > 0
    assert "attempting refund" in critical_logs[0]["message"]


def test_payment_email_failure_non_critical(deps):
    """Test that email failure doesn't fail the transaction."""
    # Configure email to fail
    deps["email"].should_fail = True
    
    # Payment should still succeed
    result = process_payment(
        amount=1000,
        currency="USD",
        card_token="tok_validtoken123456789012AB",
        customer_email="user@example.com",
        idempotency_key=str(uuid.uuid4()),
        **deps
    )
    
    assert result["status"] == "succeeded"
    
    # Verify warning was logged
    warning_logs = [log for log in deps["logger"].logs if log["level"] == "WARNING"]
    assert any("email" in log["message"].lower() for log in warning_logs)


# ============================================================================
# process_refund Tests
# ============================================================================

def test_refund_full_amount(deps):
    """Test full refund of a transaction."""
    # First create a transaction
    payment_result = process_payment(
        amount=1000,
        currency="USD",
        card_token="tok_validtoken123456789012AB",
        customer_email="user@example.com",
        idempotency_key=str(uuid.uuid4()),
        **deps
    )
    
    # Now refund it fully
    refund_result = process_refund(
        transaction_id=payment_result["transaction_id"],
        amount=1000,
        reason="requested_by_customer",
        idempotency_key=str(uuid.uuid4()),
        **deps
    )
    
    assert refund_result["amount"] == 1000
    assert refund_result["status"] == "succeeded"
    assert refund_result["transaction_id"] == payment_result["transaction_id"]
    assert "refund_id" in refund_result


def test_refund_partial_amount(deps):
    """Test partial refund of a transaction."""
    # Create a transaction
    payment_result = process_payment(
        amount=1000,
        currency="USD",
        card_token="tok_validtoken123456789012AB",
        customer_email="user@example.com",
        idempotency_key=str(uuid.uuid4()),
        **deps
    )
    
    # Partial refund
    refund_result = process_refund(
        transaction_id=payment_result["transaction_id"],
        amount=500,
        reason="requested_by_customer",
        idempotency_key=str(uuid.uuid4()),
        **deps
    )
    
    assert refund_result["amount"] == 500
    assert refund_result["status"] == "succeeded"


def test_refund_multiple_partial(deps):
    """Test multiple partial refunds up to original amount."""
    # Create a transaction
    payment_result = process_payment(
        amount=1000,
        currency="USD",
        card_token="tok_validtoken123456789012AB",
        customer_email="user@example.com",
        idempotency_key=str(uuid.uuid4()),
        **deps
    )
    
    transaction_id = payment_result["transaction_id"]
    
    # First partial refund
    refund1 = process_refund(
        transaction_id=transaction_id,
        amount=500,
        reason="requested_by_customer",
        idempotency_key=str(uuid.uuid4()),
        **deps
    )
    assert refund1["amount"] == 500
    
    # Second partial refund
    refund2 = process_refund(
        transaction_id=transaction_id,
        amount=300,
        reason="requested_by_customer",
        idempotency_key=str(uuid.uuid4()),
        **deps
    )
    assert refund2["amount"] == 300
    
    # Verify total refunded is tracked
    transaction = deps["database"].get_transaction(transaction_id)
    assert transaction["refunded_amount"] == 800


def test_refund_exceeds_original(deps):
    """Test that refund cannot exceed original amount."""
    # Create a transaction
    payment_result = process_payment(
        amount=1000,
        currency="USD",
        card_token="tok_validtoken123456789012AB",
        customer_email="user@example.com",
        idempotency_key=str(uuid.uuid4()),
        **deps
    )
    
    # Try to refund more than original
    with pytest.raises(RefundExceedsOriginal, match="exceeds remaining refundable"):
        process_refund(
            transaction_id=payment_result["transaction_id"],
            amount=1500,
            reason="requested_by_customer",
            idempotency_key=str(uuid.uuid4()),
            **deps
        )


def test_refund_exceeds_remaining(deps):
    """Test that refund cannot exceed remaining refundable amount."""
    # Create and partially refund a transaction
    payment_result = process_payment(
        amount=1000,
        currency="USD",
        card_token="tok_validtoken123456789012AB",
        customer_email="user@example.com",
        idempotency_key=str(uuid.uuid4()),
        **deps
    )
    
    transaction_id = payment_result["transaction_id"]
    
    # First refund
    process_refund(
        transaction_id=transaction_id,
        amount=500,
        reason="requested_by_customer",
        idempotency_key=str(uuid.uuid4()),
        **deps
    )
    
    # Try to refund more than remaining (500)
    with pytest.raises(RefundExceedsOriginal, match="exceeds remaining refundable"):
        process_refund(
            transaction_id=transaction_id,
            amount=600,
            reason="requested_by_customer",
            idempotency_key=str(uuid.uuid4()),
            **deps
        )


def test_refund_transaction_not_found(deps):
    """Test refund of non-existent transaction."""
    with pytest.raises(TransactionNotFound, match="Transaction not found"):
        process_refund(
            transaction_id=str(uuid.uuid4()),
            amount=500,
            reason="requested_by_customer",
            idempotency_key=str(uuid.uuid4()),
            **deps
        )


def test_refund_zero_amount(deps):
    """Test refund with zero amount."""
    # Create a transaction
    payment_result = process_payment(
        amount=1000,
        currency="USD",
        card_token="tok_validtoken123456789012AB",
        customer_email="user@example.com",
        idempotency_key=str(uuid.uuid4()),
        **deps
    )
    
    with pytest.raises(InvalidAmount, match="Refund amount must be > 0"):
        process_refund(
            transaction_id=payment_result["transaction_id"],
            amount=0,
            reason="requested_by_customer",
            idempotency_key=str(uuid.uuid4()),
            **deps
        )


def test_refund_negative_amount(deps):
    """Test refund with negative amount."""
    # Create a transaction
    payment_result = process_payment(
        amount=1000,
        currency="USD",
        card_token="tok_validtoken123456789012AB",
        customer_email="user@example.com",
        idempotency_key=str(uuid.uuid4()),
        **deps
    )
    
    with pytest.raises(InvalidAmount, match="Refund amount must be > 0"):
        process_refund(
            transaction_id=payment_result["transaction_id"],
            amount=-100,
            reason="requested_by_customer",
            idempotency_key=str(uuid.uuid4()),
            **deps
        )


def test_refund_invalid_reason(deps):
    """Test refund with invalid reason."""
    # Create a transaction
    payment_result = process_payment(
        amount=1000,
        currency="USD",
        card_token="tok_validtoken123456789012AB",
        customer_email="user@example.com",
        idempotency_key=str(uuid.uuid4()),
        **deps
    )
    
    with pytest.raises(InvalidReason, match="Reason must be one of"):
        process_refund(
            transaction_id=payment_result["transaction_id"],
            amount=500,
            reason="invalid_reason",
            idempotency_key=str(uuid.uuid4()),
            **deps
        )


def test_refund_idempotency(deps):
    """Test refund idempotency - same key returns cached result."""
    # Create a transaction
    payment_result = process_payment(
        amount=1000,
        currency="USD",
        card_token="tok_validtoken123456789012AB",
        customer_email="user@example.com",
        idempotency_key=str(uuid.uuid4()),
        **deps
    )
    
    idempotency_key = str(uuid.uuid4())
    
    # First refund
    refund1 = process_refund(
        transaction_id=payment_result["transaction_id"],
        amount=500,
        reason="requested_by_customer",
        idempotency_key=idempotency_key,
        **deps
    )
    
    initial_refund_count = len(deps["database"].refunds)
    
    # Second refund with same key
    refund2 = process_refund(
        transaction_id=payment_result["transaction_id"],
        amount=500,
        reason="requested_by_customer",
        idempotency_key=idempotency_key,
        **deps
    )
    
    # Should return same result without processing again
    assert refund1 == refund2
    assert len(deps["database"].refunds) == initial_refund_count

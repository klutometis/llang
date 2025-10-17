"""
Comprehensive Test Suite for Payment Processor
==============================================

Tests cover:
- Happy path scenarios
- Input validation
- Error handling
- Idempotency
- Edge cases
- Transaction atomicity
"""

import pytest
import uuid
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from mock_dependencies import (
    MockPaymentGateway,
    MockDatabase,
    MockEmailService,
    MockLogger,
    CardDeclinedError,
    InsufficientFundsError,
    APITimeoutError,
    APIError,
    DatabaseError,
    create_test_dependencies
)

from baseline.payment_processor import (
    PaymentProcessor,
    InvalidAmount,
    InvalidCurrency,
    InvalidCardToken,
    InvalidEmail,
    InvalidIdempotencyKey,
    InvalidDescription,
    InvalidTransactionId,
    TransactionNotFound,
    RefundExceedsOriginal,
    InvalidReason
)


@pytest.fixture
def deps():
    """Create fresh test dependencies."""
    return create_test_dependencies()


@pytest.fixture
def processor(deps):
    """Create payment processor with test dependencies."""
    return PaymentProcessor(
        gateway=deps["gateway"],
        database=deps["database"],
        email=deps["email"],
        logger=deps["logger"]
    )


# ============================================================================
# process_payment Tests
# ============================================================================

class TestProcessPayment:
    
    def test_success_usd(self, processor, deps):
        """Test successful USD payment."""
        result = processor.process_payment(
            amount=1000,
            currency="USD",
            card_token="tok_validtoken1234567890ABCD",
            customer_email="user@example.com",
            idempotency_key=str(uuid.uuid4()),
            description="Test payment"
        )
        
        assert result["status"] == "succeeded"
        assert result["amount"] == 1000
        assert result["currency"] == "USD"
        assert "transaction_id" in result
        assert "payment_gateway_id" in result
        assert "timestamp" in result
        
        # Verify database saved transaction
        transaction = deps["database"].get_transaction(result["transaction_id"])
        assert transaction is not None
        assert transaction["amount"] == 1000
        
        # Verify email was sent
        assert len(deps["email"].sent_emails) == 1
        assert deps["email"].sent_emails[0]["to"] == "user@example.com"
    
    def test_success_eur(self, processor):
        """Test successful EUR payment."""
        result = processor.process_payment(
            amount=5000,
            currency="EUR",
            card_token="tok_validtoken123456789012AB",
            customer_email="user@example.com",
            idempotency_key=str(uuid.uuid4())
        )
        
        assert result["status"] == "succeeded"
        assert result["currency"] == "EUR"
        assert result["amount"] == 5000
    
    def test_success_gbp(self, processor):
        """Test successful GBP payment."""
        result = processor.process_payment(
            amount=2500,
            currency="GBP",
            card_token="tok_validtoken123456789012AB",
            customer_email="user@example.com",
            idempotency_key=str(uuid.uuid4())
        )
        
        assert result["status"] == "succeeded"
        assert result["currency"] == "GBP"
    
    def test_amount_too_low(self, processor):
        """Test amount below minimum."""
        with pytest.raises(InvalidAmount, match="must be >= 50"):
            processor.process_payment(
                amount=25,
                currency="USD",
                card_token="tok_validtoken123456789012AB",
                customer_email="user@example.com",
                idempotency_key=str(uuid.uuid4())
            )
    
    def test_amount_at_minimum(self, processor):
        """Test amount at minimum boundary (50 cents)."""
        result = processor.process_payment(
            amount=50,
            currency="USD",
            card_token="tok_validtoken123456789012AB",
            customer_email="user@example.com",
            idempotency_key=str(uuid.uuid4())
        )
        
        assert result["status"] == "succeeded"
        assert result["amount"] == 50
    
    def test_amount_too_high(self, processor):
        """Test amount above maximum."""
        with pytest.raises(InvalidAmount, match="must be <= 10000000"):
            processor.process_payment(
                amount=10000001,
                currency="USD",
                card_token="tok_validtoken123456789012AB",
                customer_email="user@example.com",
                idempotency_key=str(uuid.uuid4())
            )
    
    def test_amount_at_maximum(self, processor):
        """Test amount at maximum boundary (10M cents = $100k)."""
        result = processor.process_payment(
            amount=10000000,
            currency="USD",
            card_token="tok_validtoken123456789012AB",
            customer_email="user@example.com",
            idempotency_key=str(uuid.uuid4())
        )
        
        assert result["status"] == "succeeded"
        assert result["amount"] == 10000000
    
    def test_invalid_currency(self, processor):
        """Test invalid currency code."""
        with pytest.raises(InvalidCurrency, match="must be USD, EUR, or GBP"):
            processor.process_payment(
                amount=1000,
                currency="JPY",
                card_token="tok_validtoken123456789012AB",
                customer_email="user@example.com",
                idempotency_key=str(uuid.uuid4())
            )
    
    def test_invalid_token_format(self, processor):
        """Test invalid card token format."""
        with pytest.raises(InvalidCardToken, match="Invalid card token format"):
            processor.process_payment(
                amount=1000,
                currency="USD",
                card_token="invalid_token",
                customer_email="user@example.com",
                idempotency_key=str(uuid.uuid4())
            )
    
    def test_invalid_token_too_short(self, processor):
        """Test token with correct prefix but too short."""
        with pytest.raises(InvalidCardToken):
            processor.process_payment(
                amount=1000,
                currency="USD",
                card_token="tok_short",
                customer_email="user@example.com",
                idempotency_key=str(uuid.uuid4())
            )
    
    def test_invalid_email_no_at(self, processor):
        """Test email without @ symbol."""
        with pytest.raises(InvalidEmail, match="Invalid email format"):
            processor.process_payment(
                amount=1000,
                currency="USD",
                card_token="tok_validtoken123456789012AB",
                customer_email="not-an-email",
                idempotency_key=str(uuid.uuid4())
            )
    
    def test_invalid_email_no_domain(self, processor):
        """Test email without domain."""
        with pytest.raises(InvalidEmail):
            processor.process_payment(
                amount=1000,
                currency="USD",
                card_token="tok_validtoken123456789012AB",
                customer_email="user@",
                idempotency_key=str(uuid.uuid4())
            )
    
    def test_invalid_idempotency_key(self, processor):
        """Test invalid idempotency key format."""
        with pytest.raises(InvalidIdempotencyKey, match="must be UUID format"):
            processor.process_payment(
                amount=1000,
                currency="USD",
                card_token="tok_validtoken123456789012AB",
                customer_email="user@example.com",
                idempotency_key="not-a-uuid"
            )
    
    def test_description_too_long(self, processor):
        """Test description exceeding max length."""
        long_description = "x" * 501
        
        with pytest.raises(InvalidDescription, match="must be <= 500 chars"):
            processor.process_payment(
                amount=1000,
                currency="USD",
                card_token="tok_validtoken123456789012AB",
                customer_email="user@example.com",
                idempotency_key=str(uuid.uuid4()),
                description=long_description
            )
    
    def test_description_at_max_length(self, processor):
        """Test description at exactly max length (500 chars)."""
        max_description = "x" * 500
        
        result = processor.process_payment(
            amount=1000,
            currency="USD",
            card_token="tok_validtoken123456789012AB",
            customer_email="user@example.com",
            idempotency_key=str(uuid.uuid4()),
            description=max_description
        )
        
        assert result["status"] == "succeeded"
    
    def test_card_declined(self, processor, deps):
        """Test card declined by gateway."""
        with pytest.raises(CardDeclinedError, match="card was declined"):
            processor.process_payment(
                amount=1000,
                currency="USD",
                card_token="tok_chargeDeclined123456ABCD",
                customer_email="user@example.com",
                idempotency_key=str(uuid.uuid4())
            )
        
        # Verify no transaction was saved
        assert len(deps["database"].transactions) == 0
    
    def test_insufficient_funds(self, processor, deps):
        """Test insufficient funds error."""
        with pytest.raises(InsufficientFundsError, match="insufficient funds"):
            processor.process_payment(
                amount=1000,
                currency="USD",
                card_token="tok_insufficientFunds1234ABC",
                customer_email="user@example.com",
                idempotency_key=str(uuid.uuid4())
            )
        
        # Verify no transaction was saved
        assert len(deps["database"].transactions) == 0
    
    def test_api_timeout(self, processor, deps):
        """Test API timeout."""
        with pytest.raises(APITimeoutError, match="timed out"):
            processor.process_payment(
                amount=1000,
                currency="USD",
                card_token="tok_timeout123456789012ABCDE",
                customer_email="user@example.com",
                idempotency_key=str(uuid.uuid4())
            )
        
        # Verify no transaction was saved
        assert len(deps["database"].transactions) == 0
    
    def test_api_error(self, processor, deps):
        """Test generic API error."""
        with pytest.raises(APIError):
            processor.process_payment(
                amount=1000,
                currency="USD",
                card_token="tok_apierror123456789012ABCD",
                customer_email="user@example.com",
                idempotency_key=str(uuid.uuid4())
            )
        
        # Verify no transaction was saved
        assert len(deps["database"].transactions) == 0
    
    def test_idempotency_replay(self, processor, deps):
        """Test idempotency - same key returns cached result."""
        idempotency_key = str(uuid.uuid4())
        
        result1 = processor.process_payment(
            amount=1000,
            currency="USD",
            card_token="tok_validtoken123456789012AB",
            customer_email="user@example.com",
            idempotency_key=idempotency_key
        )
        
        result2 = processor.process_payment(
            amount=1000,
            currency="USD",
            card_token="tok_validtoken123456789012AB",
            customer_email="user@example.com",
            idempotency_key=idempotency_key
        )
        
        # Should return same transaction_id
        assert result1["transaction_id"] == result2["transaction_id"]
        
        # Should only have one transaction in database
        assert len(deps["database"].transactions) == 1
        
        # Gateway should only be called once
        assert deps["gateway"].call_count == 1
    
    def test_database_failure_triggers_refund(self, processor, deps):
        """Test that database failure after API success triggers emergency refund."""
        # Configure database to fail
        deps["database"].should_fail = True
        
        with pytest.raises(DatabaseError, match="Failed to save transaction"):
            processor.process_payment(
                amount=1000,
                currency="USD",
                card_token="tok_validtoken123456789012AB",
                customer_email="user@example.com",
                idempotency_key=str(uuid.uuid4())
            )
        
        # Verify refund was attempted
        assert len(deps["gateway"].refunds) == 1
        
        # Verify critical log entry
        critical_logs = [log for log in deps["logger"].logs if log["level"] == "CRITICAL"]
        assert len(critical_logs) >= 1
        assert "Database save failed" in critical_logs[0]["message"]
    
    def test_email_failure_does_not_fail_transaction(self, processor, deps):
        """Test that email failure does NOT fail the transaction."""
        # Configure email to fail
        deps["email"].should_fail = True
        
        result = processor.process_payment(
            amount=1000,
            currency="USD",
            card_token="tok_validtoken123456789012AB",
            customer_email="user@example.com",
            idempotency_key=str(uuid.uuid4())
        )
        
        # Transaction should still succeed
        assert result["status"] == "succeeded"
        
        # Verify warning was logged
        warning_logs = [log for log in deps["logger"].logs if log["level"] == "WARNING"]
        assert any("email" in log["message"].lower() for log in warning_logs)


# ============================================================================
# process_refund Tests
# ============================================================================

class TestProcessRefund:
    
    def test_full_refund(self, processor, deps):
        """Test full refund of transaction."""
        # Create transaction first
        payment = processor.process_payment(
            amount=1000,
            currency="USD",
            card_token="tok_validtoken123456789012AB",
            customer_email="user@example.com",
            idempotency_key=str(uuid.uuid4())
        )
        
        # Refund it
        result = processor.process_refund(
            transaction_id=payment["transaction_id"],
            amount=1000,
            reason="requested_by_customer",
            idempotency_key=str(uuid.uuid4())
        )
        
        assert result["status"] == "succeeded"
        assert result["amount"] == 1000
        assert result["transaction_id"] == payment["transaction_id"]
        assert "refund_id" in result
        
        # Verify transaction refunded_amount updated
        transaction = deps["database"].get_transaction(payment["transaction_id"])
        assert transaction["refunded_amount"] == 1000
    
    def test_partial_refund(self, processor, deps):
        """Test partial refund."""
        payment = processor.process_payment(
            amount=1000,
            currency="USD",
            card_token="tok_validtoken123456789012AB",
            customer_email="user@example.com",
            idempotency_key=str(uuid.uuid4())
        )
        
        result = processor.process_refund(
            transaction_id=payment["transaction_id"],
            amount=500,
            reason="requested_by_customer",
            idempotency_key=str(uuid.uuid4())
        )
        
        assert result["amount"] == 500
        
        # Verify transaction refunded_amount updated
        transaction = deps["database"].get_transaction(payment["transaction_id"])
        assert transaction["refunded_amount"] == 500
    
    def test_multiple_partial_refunds(self, processor, deps):
        """Test multiple partial refunds on same transaction."""
        payment = processor.process_payment(
            amount=1000,
            currency="USD",
            card_token="tok_validtoken123456789012AB",
            customer_email="user@example.com",
            idempotency_key=str(uuid.uuid4())
        )
        
        # First partial refund
        refund1 = processor.process_refund(
            transaction_id=payment["transaction_id"],
            amount=300,
            reason="requested_by_customer",
            idempotency_key=str(uuid.uuid4())
        )
        assert refund1["amount"] == 300
        
        # Second partial refund
        refund2 = processor.process_refund(
            transaction_id=payment["transaction_id"],
            amount=500,
            reason="requested_by_customer",
            idempotency_key=str(uuid.uuid4())
        )
        assert refund2["amount"] == 500
        
        # Verify total refunded amount
        transaction = deps["database"].get_transaction(payment["transaction_id"])
        assert transaction["refunded_amount"] == 800
        
        # Should still have 200 cents refundable
        remaining = transaction["amount"] - transaction["refunded_amount"]
        assert remaining == 200
    
    def test_refund_exceeds_original(self, processor):
        """Test refund amount exceeding original."""
        payment = processor.process_payment(
            amount=1000,
            currency="USD",
            card_token="tok_validtoken123456789012AB",
            customer_email="user@example.com",
            idempotency_key=str(uuid.uuid4())
        )
        
        with pytest.raises(RefundExceedsOriginal, match="exceeds remaining"):
            processor.process_refund(
                transaction_id=payment["transaction_id"],
                amount=1500,
                reason="requested_by_customer",
                idempotency_key=str(uuid.uuid4())
            )
    
    def test_refund_exceeds_remaining_after_partial(self, processor):
        """Test refund exceeding remaining amount after partial refund."""
        payment = processor.process_payment(
            amount=1000,
            currency="USD",
            card_token="tok_validtoken123456789012AB",
            customer_email="user@example.com",
            idempotency_key=str(uuid.uuid4())
        )
        
        # First refund 500
        processor.process_refund(
            transaction_id=payment["transaction_id"],
            amount=500,
            reason="requested_by_customer",
            idempotency_key=str(uuid.uuid4())
        )
        
        # Try to refund 600 (only 500 remaining)
        with pytest.raises(RefundExceedsOriginal, match="exceeds remaining 500"):
            processor.process_refund(
                transaction_id=payment["transaction_id"],
                amount=600,
                reason="requested_by_customer",
                idempotency_key=str(uuid.uuid4())
            )
    
    def test_transaction_not_found(self, processor):
        """Test refund for non-existent transaction."""
        fake_transaction_id = str(uuid.uuid4())
        
        with pytest.raises(TransactionNotFound, match="not found"):
            processor.process_refund(
                transaction_id=fake_transaction_id,
                amount=500,
                reason="requested_by_customer",
                idempotency_key=str(uuid.uuid4())
            )
    
    def test_invalid_transaction_id_format(self, processor):
        """Test invalid transaction ID format."""
        with pytest.raises(InvalidTransactionId, match="must be UUID format"):
            processor.process_refund(
                transaction_id="not-a-uuid",
                amount=500,
                reason="requested_by_customer",
                idempotency_key=str(uuid.uuid4())
            )
    
    def test_zero_amount(self, processor):
        """Test refund with zero amount."""
        payment = processor.process_payment(
            amount=1000,
            currency="USD",
            card_token="tok_validtoken123456789012AB",
            customer_email="user@example.com",
            idempotency_key=str(uuid.uuid4())
        )
        
        with pytest.raises(InvalidAmount, match="must be > 0"):
            processor.process_refund(
                transaction_id=payment["transaction_id"],
                amount=0,
                reason="requested_by_customer",
                idempotency_key=str(uuid.uuid4())
            )
    
    def test_negative_amount(self, processor):
        """Test refund with negative amount."""
        payment = processor.process_payment(
            amount=1000,
            currency="USD",
            card_token="tok_validtoken123456789012AB",
            customer_email="user@example.com",
            idempotency_key=str(uuid.uuid4())
        )
        
        with pytest.raises(InvalidAmount, match="must be > 0"):
            processor.process_refund(
                transaction_id=payment["transaction_id"],
                amount=-100,
                reason="requested_by_customer",
                idempotency_key=str(uuid.uuid4())
            )
    
    def test_invalid_reason(self, processor):
        """Test invalid refund reason."""
        payment = processor.process_payment(
            amount=1000,
            currency="USD",
            card_token="tok_validtoken123456789012AB",
            customer_email="user@example.com",
            idempotency_key=str(uuid.uuid4())
        )
        
        with pytest.raises(InvalidReason, match="must be one of"):
            processor.process_refund(
                transaction_id=payment["transaction_id"],
                amount=500,
                reason="invalid_reason",
                idempotency_key=str(uuid.uuid4())
            )
    
    def test_all_valid_reasons(self, processor):
        """Test all valid refund reasons."""
        valid_reasons = ["duplicate", "fraudulent", "requested_by_customer"]
        
        for reason in valid_reasons:
            payment = processor.process_payment(
                amount=1000,
                currency="USD",
                card_token="tok_validtoken123456789012AB",
                customer_email="user@example.com",
                idempotency_key=str(uuid.uuid4())
            )
            
            result = processor.process_refund(
                transaction_id=payment["transaction_id"],
                amount=1000,
                reason=reason,
                idempotency_key=str(uuid.uuid4())
            )
            
            assert result["status"] == "succeeded"
    
    def test_refund_idempotency(self, processor, deps):
        """Test refund idempotency."""
        payment = processor.process_payment(
            amount=1000,
            currency="USD",
            card_token="tok_validtoken123456789012AB",
            customer_email="user@example.com",
            idempotency_key=str(uuid.uuid4())
        )
        
        idempotency_key = str(uuid.uuid4())
        
        # First refund
        refund1 = processor.process_refund(
            transaction_id=payment["transaction_id"],
            amount=500,
            reason="requested_by_customer",
            idempotency_key=idempotency_key
        )
        
        # Second refund with same key
        refund2 = processor.process_refund(
            transaction_id=payment["transaction_id"],
            amount=500,
            reason="requested_by_customer",
            idempotency_key=idempotency_key
        )
        
        # Should return same refund_id
        assert refund1["refund_id"] == refund2["refund_id"]
        
        # Should only have one refund record
        assert len(deps["database"].refunds) == 1
        
        # Refunded amount should only be 500, not 1000
        transaction = deps["database"].get_transaction(payment["transaction_id"])
        assert transaction["refunded_amount"] == 500
    
    def test_database_failure_logs_critical(self, processor, deps):
        """Test that database failure after API success logs critical alert."""
        payment = processor.process_payment(
            amount=1000,
            currency="USD",
            card_token="tok_validtoken123456789012AB",
            customer_email="user@example.com",
            idempotency_key=str(uuid.uuid4())
        )
        
        # Configure database to fail
        deps["database"].should_fail = True
        
        with pytest.raises(DatabaseError):
            processor.process_refund(
                transaction_id=payment["transaction_id"],
                amount=500,
                reason="requested_by_customer",
                idempotency_key=str(uuid.uuid4())
            )
        
        # Verify critical log entry
        critical_logs = [log for log in deps["logger"].logs if log["level"] == "CRITICAL"]
        assert len(critical_logs) >= 1
        assert "manual reconciliation" in critical_logs[0]["message"].lower()

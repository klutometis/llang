"""
Baseline Implementation: Payment Processor
==========================================

Implementation approach:
- Direct from problem description
- Natural/intuitive coding style
- Uses mock dependencies via dependency injection
- Attempts to handle requirements comprehensively

This represents what a skilled developer would write WITHOUT
a formal specification forcing explicit enumeration of edge cases.
"""

import uuid
import sys
import os

# Add parent directory to path to import mock_dependencies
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
    NetworkError,
    DatabaseError,
    is_valid_uuid,
    is_valid_email,
    is_valid_card_token
)
from typing import Dict, Any, Optional
from datetime import datetime, UTC


# ============================================================================
# Custom Exceptions
# ============================================================================

class PaymentError(Exception):
    """Base payment processing error."""
    pass


class InvalidAmount(PaymentError):
    """Invalid payment amount."""
    pass


class InvalidCurrency(PaymentError):
    """Invalid currency code."""
    pass


class InvalidCardToken(PaymentError):
    """Invalid card token format."""
    pass


class InvalidEmail(PaymentError):
    """Invalid email format."""
    pass


class InvalidIdempotencyKey(PaymentError):
    """Invalid idempotency key format."""
    pass


class InvalidDescription(PaymentError):
    """Invalid description."""
    pass


class InvalidTransactionId(PaymentError):
    """Invalid transaction ID format."""
    pass


class TransactionNotFound(PaymentError):
    """Transaction not found in database."""
    pass


class RefundExceedsOriginal(PaymentError):
    """Refund amount exceeds remaining refundable amount."""
    pass


class InvalidReason(PaymentError):
    """Invalid refund reason."""
    pass


# ============================================================================
# Payment Processor
# ============================================================================

class PaymentProcessor:
    """
    Payment processor with charge and refund capabilities.
    
    Uses dependency injection for testability.
    """
    
    def __init__(
        self,
        gateway: MockPaymentGateway,
        database: MockDatabase,
        email: MockEmailService,
        logger: MockLogger
    ):
        self.gateway = gateway
        self.database = database
        self.email = email
        self.logger = logger
    
    def process_payment(
        self,
        amount: int,
        currency: str,
        card_token: str,
        customer_email: str,
        idempotency_key: str,
        description: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Process a payment charge.
        
        Args:
            amount: Amount in cents (50-10000000)
            currency: Currency code (USD, EUR, GBP)
            card_token: Payment token (tok_XXXXXXXXXXXXXXXXXXXXXXXX)
            customer_email: Customer email for receipt
            idempotency_key: UUID for idempotency
            description: Optional payment description
            
        Returns:
            Transaction result dict
            
        Raises:
            Various PaymentError subclasses for validation/processing errors
        """
        
        # Validate inputs
        self._validate_payment_inputs(
            amount, currency, card_token, customer_email, idempotency_key, description
        )
        
        # Check idempotency cache
        cached = self.database.check_idempotency(idempotency_key)
        if cached:
            self.logger.info("Idempotency key replay", key=idempotency_key)
            return cached
        
        # Generate transaction ID
        transaction_id = str(uuid.uuid4())
        
        # Call payment gateway
        try:
            charge = self.gateway.charge(
                amount=amount,
                currency=currency,
                token=card_token,
                description=description or ""
            )
            payment_gateway_id = charge["id"]
            
            self.logger.info(
                "Payment gateway charge succeeded",
                transaction_id=transaction_id,
                gateway_id=payment_gateway_id,
                amount=amount
            )
            
        except CardDeclinedError as e:
            self.logger.warning("Card declined", transaction_id=transaction_id, error=str(e))
            raise
        except InsufficientFundsError as e:
            self.logger.warning("Insufficient funds", transaction_id=transaction_id, error=str(e))
            raise
        except APITimeoutError as e:
            self.logger.error("API timeout", transaction_id=transaction_id, error=str(e))
            raise
        except (APIError, NetworkError) as e:
            self.logger.error("API error", transaction_id=transaction_id, error=str(e))
            raise
        
        # Save to database
        timestamp = datetime.now(UTC).isoformat() + "Z"
        transaction = {
            "transaction_id": transaction_id,
            "amount": amount,
            "currency": currency,
            "card_token": card_token,
            "customer_email": customer_email,
            "description": description,
            "status": "succeeded",
            "payment_gateway_id": payment_gateway_id,
            "timestamp": timestamp,
            "refunded_amount": 0
        }
        
        try:
            self.database.save_transaction(transaction)
            self.logger.info("Transaction saved", transaction_id=transaction_id)
        except DatabaseError as e:
            # CRITICAL: API succeeded but DB failed - must refund
            self.logger.critical(
                "Database save failed after successful charge - attempting refund",
                transaction_id=transaction_id,
                gateway_id=payment_gateway_id
            )
            
            try:
                self.gateway.refund(payment_gateway_id, amount, reason="database_failure")
                self.logger.info("Emergency refund succeeded", transaction_id=transaction_id)
            except Exception as refund_error:
                self.logger.critical(
                    "Emergency refund FAILED - manual reconciliation required",
                    transaction_id=transaction_id,
                    gateway_id=payment_gateway_id,
                    refund_error=str(refund_error)
                )
            
            raise DatabaseError(f"Failed to save transaction: {e}")
        
        # Send receipt email (non-blocking - failure should not fail transaction)
        try:
            email_sent = self.email.send_receipt(
                to=customer_email,
                transaction_id=transaction_id,
                amount=amount,
                currency=currency
            )
            if email_sent:
                self.logger.info("Receipt email sent", transaction_id=transaction_id)
            else:
                self.logger.warning("Receipt email failed", transaction_id=transaction_id)
        except Exception as e:
            self.logger.warning("Receipt email exception", transaction_id=transaction_id, error=str(e))
        
        # Build result
        result = {
            "transaction_id": transaction_id,
            "amount": amount,
            "currency": currency,
            "status": "succeeded",
            "payment_gateway_id": payment_gateway_id,
            "timestamp": timestamp
        }
        
        # Cache for idempotency
        self.database.cache_result(idempotency_key, result)
        
        return result
    
    def process_refund(
        self,
        transaction_id: str,
        amount: int,
        reason: str,
        idempotency_key: str
    ) -> Dict[str, Any]:
        """
        Process a refund for a transaction.
        
        Args:
            transaction_id: Original transaction UUID
            amount: Amount to refund in cents
            reason: Refund reason (duplicate, fraudulent, requested_by_customer)
            idempotency_key: UUID for idempotency
            
        Returns:
            Refund result dict
            
        Raises:
            Various PaymentError subclasses for validation/processing errors
        """
        
        # Validate inputs
        self._validate_refund_inputs(transaction_id, amount, reason, idempotency_key)
        
        # Check idempotency cache
        cached = self.database.check_idempotency(idempotency_key)
        if cached:
            self.logger.info("Idempotency key replay", key=idempotency_key)
            return cached
        
        # Lookup original transaction
        transaction = self.database.get_transaction(transaction_id)
        if not transaction:
            raise TransactionNotFound(f"Transaction {transaction_id} not found")
        
        # Validate refund amount
        original_amount = transaction["amount"]
        refunded_amount = transaction.get("refunded_amount", 0)
        remaining = original_amount - refunded_amount
        
        if amount > remaining:
            raise RefundExceedsOriginal(
                f"Refund amount {amount} exceeds remaining {remaining} "
                f"(original: {original_amount}, already refunded: {refunded_amount})"
            )
        
        # Call payment gateway for refund
        payment_gateway_id = transaction["payment_gateway_id"]
        
        try:
            refund_response = self.gateway.refund(
                charge_id=payment_gateway_id,
                amount=amount,
                reason=reason
            )
            
            self.logger.info(
                "Refund API succeeded",
                transaction_id=transaction_id,
                refund_amount=amount
            )
            
        except APIError as e:
            self.logger.error("Refund API failed", transaction_id=transaction_id, error=str(e))
            raise
        
        # Generate refund ID
        refund_id = str(uuid.uuid4())
        timestamp = datetime.now(UTC).isoformat() + "Z"
        
        # Save refund record
        refund = {
            "refund_id": refund_id,
            "transaction_id": transaction_id,
            "amount": amount,
            "reason": reason,
            "status": "succeeded",
            "timestamp": timestamp
        }
        
        try:
            self.database.save_refund(refund)
            self.logger.info("Refund saved", refund_id=refund_id)
        except DatabaseError as e:
            # CRITICAL: API succeeded but DB failed
            self.logger.critical(
                "Database save failed after successful refund - manual reconciliation required",
                refund_id=refund_id,
                transaction_id=transaction_id,
                amount=amount
            )
            raise DatabaseError(f"Failed to save refund: {e}")
        
        # Update transaction refunded_amount
        try:
            self.database.update_transaction_refunded_amount(transaction_id, amount)
            self.logger.info(
                "Transaction refunded amount updated",
                transaction_id=transaction_id,
                new_refunded_amount=refunded_amount + amount
            )
        except DatabaseError as e:
            self.logger.critical(
                "Failed to update refunded amount - manual reconciliation required",
                transaction_id=transaction_id,
                refund_id=refund_id
            )
            raise
        
        # Build result
        result = {
            "refund_id": refund_id,
            "transaction_id": transaction_id,
            "amount": amount,
            "status": "succeeded",
            "timestamp": timestamp
        }
        
        # Cache for idempotency
        self.database.cache_result(idempotency_key, result)
        
        return result
    
    def _validate_payment_inputs(
        self,
        amount: int,
        currency: str,
        card_token: str,
        customer_email: str,
        idempotency_key: str,
        description: Optional[str]
    ) -> None:
        """Validate payment inputs."""
        
        # Validate amount
        if amount < 50:
            raise InvalidAmount(f"Amount must be >= 50 cents, got {amount}")
        if amount > 10000000:
            raise InvalidAmount(f"Amount must be <= 10000000 cents, got {amount}")
        
        # Validate currency
        if currency not in ["USD", "EUR", "GBP"]:
            raise InvalidCurrency(f"Currency must be USD, EUR, or GBP, got {currency}")
        
        # Validate card token
        if not is_valid_card_token(card_token):
            raise InvalidCardToken(f"Invalid card token format: {card_token}")
        
        # Validate email
        if not is_valid_email(customer_email):
            raise InvalidEmail(f"Invalid email format: {customer_email}")
        
        # Validate idempotency key
        if not is_valid_uuid(idempotency_key):
            raise InvalidIdempotencyKey(f"Idempotency key must be UUID format, got {idempotency_key}")
        
        # Validate description
        if description and len(description) > 500:
            raise InvalidDescription(f"Description must be <= 500 chars, got {len(description)}")
    
    def _validate_refund_inputs(
        self,
        transaction_id: str,
        amount: int,
        reason: str,
        idempotency_key: str
    ) -> None:
        """Validate refund inputs."""
        
        # Validate transaction ID
        if not is_valid_uuid(transaction_id):
            raise InvalidTransactionId(f"Transaction ID must be UUID format, got {transaction_id}")
        
        # Validate amount
        if amount <= 0:
            raise InvalidAmount(f"Refund amount must be > 0, got {amount}")
        
        # Validate reason
        valid_reasons = ["duplicate", "fraudulent", "requested_by_customer"]
        if reason not in valid_reasons:
            raise InvalidReason(f"Reason must be one of {valid_reasons}, got {reason}")
        
        # Validate idempotency key
        if not is_valid_uuid(idempotency_key):
            raise InvalidIdempotencyKey(f"Idempotency key must be UUID format, got {idempotency_key}")

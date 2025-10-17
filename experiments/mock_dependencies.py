"""
Mock dependencies for payment processor experiments.

Provides lightweight test doubles for:
- Payment Gateway API (HTTP)
- Database
- Email Service
- Logger

Both baseline and spec-first implementations use these mocks
to ensure fair comparison.
"""

import uuid
import re
from typing import Dict, Any, Optional, List
from datetime import datetime, UTC


# ============================================================================
# Custom Exceptions
# ============================================================================

class PaymentGatewayError(Exception):
    """Base class for payment gateway errors."""
    pass


class CardDeclinedError(PaymentGatewayError):
    """Card was declined by the issuer."""
    pass


class InsufficientFundsError(PaymentGatewayError):
    """Card has insufficient funds."""
    pass


class APITimeoutError(PaymentGatewayError):
    """API request timed out."""
    pass


class APIError(PaymentGatewayError):
    """Generic API error."""
    pass


class NetworkError(PaymentGatewayError):
    """Network connection failed."""
    pass


class DatabaseError(Exception):
    """Database operation failed."""
    pass


# ============================================================================
# Mock Payment Gateway
# ============================================================================

class MockPaymentGateway:
    """
    Mock payment gateway that simulates Stripe-like API behavior.
    
    Special tokens trigger different responses:
    - tok_chargeDeclined* -> CardDeclinedError
    - tok_insufficientFunds* -> InsufficientFundsError
    - tok_timeout* -> APITimeoutError
    - tok_apierror* -> APIError
    - tok_network* -> NetworkError
    - tok_valid* -> Success
    """
    
    def __init__(self):
        self.charges: Dict[str, Dict[str, Any]] = {}
        self.refunds: Dict[str, Dict[str, Any]] = {}
        self.call_count = 0
    
    def charge(self, amount: int, currency: str, token: str, description: str = "") -> Dict[str, Any]:
        """
        Simulate charging a card.
        
        Args:
            amount: Amount in cents
            currency: Currency code (USD, EUR, GBP)
            token: Card token
            description: Payment description
            
        Returns:
            Charge object with id, status, amount, currency
            
        Raises:
            CardDeclinedError: If token indicates decline
            InsufficientFundsError: If token indicates insufficient funds
            APITimeoutError: If token indicates timeout
            APIError: If token indicates API error
            NetworkError: If token indicates network error
        """
        self.call_count += 1
        
        # Simulate different error scenarios based on token
        if "chargeDeclined" in token:
            raise CardDeclinedError("Your card was declined")
        
        if "insufficientFunds" in token:
            raise InsufficientFundsError("Your card has insufficient funds")
        
        if "timeout" in token:
            raise APITimeoutError("Request timed out after 30 seconds")
        
        if "apierror" in token:
            raise APIError("Payment gateway returned an error")
        
        if "network" in token:
            raise NetworkError("Network connection failed")
        
        # Success case
        charge_id = f"ch_{uuid.uuid4().hex[:24]}"
        charge = {
            "id": charge_id,
            "status": "succeeded",
            "amount": amount,
            "currency": currency,
            "description": description,
            "created": datetime.now(UTC).isoformat()
        }
        
        self.charges[charge_id] = charge
        return charge
    
    def refund(self, charge_id: str, amount: int, reason: str = "") -> Dict[str, Any]:
        """
        Simulate refunding a charge.
        
        Args:
            charge_id: Original charge ID
            amount: Amount to refund in cents
            reason: Refund reason
            
        Returns:
            Refund object with id, status, amount
            
        Raises:
            APIError: If charge_id not found or other error
        """
        self.call_count += 1
        
        # Check if charge exists
        if charge_id not in self.charges:
            raise APIError(f"No such charge: {charge_id}")
        
        # Success case
        refund_id = f"re_{uuid.uuid4().hex[:24]}"
        refund = {
            "id": refund_id,
            "charge": charge_id,
            "status": "succeeded",
            "amount": amount,
            "reason": reason,
            "created": datetime.now(UTC).isoformat()
        }
        
        self.refunds[refund_id] = refund
        return refund
    
    def reset(self):
        """Reset mock state for testing."""
        self.charges.clear()
        self.refunds.clear()
        self.call_count = 0


# ============================================================================
# Mock Database
# ============================================================================

class MockDatabase:
    """
    Mock database for storing transactions and refunds.
    
    Simulates:
    - Transaction storage
    - Refund storage
    - Idempotency key caching
    - Atomic operations
    """
    
    def __init__(self, should_fail: bool = False):
        self.transactions: Dict[str, Dict[str, Any]] = {}
        self.refunds: Dict[str, Dict[str, Any]] = {}
        self.idempotency_cache: Dict[str, Dict[str, Any]] = {}
        self.should_fail = should_fail  # For testing failure scenarios
        self.write_count = 0
        self.read_count = 0
    
    def save_transaction(self, transaction: Dict[str, Any]) -> None:
        """
        Save a transaction record.
        
        Args:
            transaction: Transaction data including transaction_id
            
        Raises:
            DatabaseError: If configured to fail
        """
        self.write_count += 1
        
        if self.should_fail:
            raise DatabaseError("Database write failed")
        
        transaction_id = transaction["transaction_id"]
        
        # Initialize refunded_amount if not present
        if "refunded_amount" not in transaction:
            transaction["refunded_amount"] = 0
        
        self.transactions[transaction_id] = transaction.copy()
    
    def get_transaction(self, transaction_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a transaction by ID.
        
        Args:
            transaction_id: Transaction UUID
            
        Returns:
            Transaction data or None if not found
        """
        self.read_count += 1
        return self.transactions.get(transaction_id)
    
    def save_refund(self, refund: Dict[str, Any]) -> None:
        """
        Save a refund record.
        
        Args:
            refund: Refund data including refund_id
            
        Raises:
            DatabaseError: If configured to fail
        """
        self.write_count += 1
        
        if self.should_fail:
            raise DatabaseError("Database write failed")
        
        refund_id = refund["refund_id"]
        self.refunds[refund_id] = refund.copy()
    
    def update_transaction_refunded_amount(self, transaction_id: str, amount: int) -> None:
        """
        Update the refunded amount for a transaction (atomic operation).
        
        Args:
            transaction_id: Transaction UUID
            amount: Additional amount being refunded
            
        Raises:
            DatabaseError: If transaction not found or write fails
        """
        self.write_count += 1
        
        if self.should_fail:
            raise DatabaseError("Database update failed")
        
        if transaction_id not in self.transactions:
            raise DatabaseError(f"Transaction {transaction_id} not found")
        
        # Atomic update
        transaction = self.transactions[transaction_id]
        current_refunded = transaction.get("refunded_amount", 0)
        transaction["refunded_amount"] = current_refunded + amount
    
    def check_idempotency(self, key: str) -> Optional[Dict[str, Any]]:
        """
        Check if an idempotency key has been used before.
        
        Args:
            key: Idempotency key (UUID format)
            
        Returns:
            Cached result if key exists, None otherwise
        """
        self.read_count += 1
        return self.idempotency_cache.get(key)
    
    def cache_result(self, key: str, result: Dict[str, Any]) -> None:
        """
        Cache a result for idempotency.
        
        Args:
            key: Idempotency key
            result: Result to cache
        """
        self.write_count += 1
        self.idempotency_cache[key] = result.copy()
    
    def reset(self):
        """Reset mock state for testing."""
        self.transactions.clear()
        self.refunds.clear()
        self.idempotency_cache.clear()
        self.write_count = 0
        self.read_count = 0
        self.should_fail = False


# ============================================================================
# Mock Email Service
# ============================================================================

class MockEmailService:
    """
    Mock email service for sending receipts.
    
    Email failures are non-critical and should not fail transactions.
    """
    
    def __init__(self, should_fail: bool = False):
        self.sent_emails: List[Dict[str, Any]] = []
        self.should_fail = should_fail
        self.send_count = 0
    
    def send_receipt(self, to: str, transaction_id: str, amount: int, currency: str) -> bool:
        """
        Send a receipt email.
        
        Args:
            to: Recipient email address
            transaction_id: Transaction ID for receipt
            amount: Amount charged
            currency: Currency code
            
        Returns:
            True if sent successfully, False if failed
        """
        self.send_count += 1
        
        if self.should_fail:
            return False
        
        email = {
            "to": to,
            "subject": f"Receipt for payment {transaction_id}",
            "amount": amount,
            "currency": currency,
            "sent_at": datetime.now(UTC).isoformat()
        }
        
        self.sent_emails.append(email)
        return True
    
    def reset(self):
        """Reset mock state for testing."""
        self.sent_emails.clear()
        self.send_count = 0
        self.should_fail = False


# ============================================================================
# Mock Logger
# ============================================================================

class MockLogger:
    """
    Mock logger for audit trail.
    
    Captures all log entries for verification.
    """
    
    def __init__(self):
        self.logs: List[Dict[str, Any]] = []
    
    def log(self, level: str, message: str, **kwargs) -> None:
        """
        Log a message with metadata.
        
        Args:
            level: Log level (INFO, WARNING, ERROR, CRITICAL)
            message: Log message
            **kwargs: Additional metadata
        """
        log_entry = {
            "level": level,
            "message": message,
            "timestamp": datetime.now(UTC).isoformat(),
            **kwargs
        }
        self.logs.append(log_entry)
    
    def info(self, message: str, **kwargs):
        """Log info level message."""
        self.log("INFO", message, **kwargs)
    
    def warning(self, message: str, **kwargs):
        """Log warning level message."""
        self.log("WARNING", message, **kwargs)
    
    def error(self, message: str, **kwargs):
        """Log error level message."""
        self.log("ERROR", message, **kwargs)
    
    def critical(self, message: str, **kwargs):
        """Log critical level message."""
        self.log("CRITICAL", message, **kwargs)
    
    def reset(self):
        """Reset mock state for testing."""
        self.logs.clear()


# ============================================================================
# Validation Helpers
# ============================================================================

def is_valid_uuid(value: str) -> bool:
    """Check if string is a valid UUID."""
    try:
        uuid.UUID(value)
        return True
    except (ValueError, AttributeError):
        return False


def is_valid_email(email: str) -> bool:
    """Check if string is a valid email format (simple regex)."""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email))


def is_valid_card_token(token: str) -> bool:
    """Check if token matches expected format: tok_[24 alphanumeric chars]."""
    pattern = r'^tok_[a-zA-Z0-9]{24}$'
    return bool(re.match(pattern, token))


# ============================================================================
# Test Fixtures
# ============================================================================

def create_test_dependencies(
    gateway_should_fail: bool = False,
    db_should_fail: bool = False,
    email_should_fail: bool = False
) -> Dict[str, Any]:
    """
    Create a set of mock dependencies for testing.
    
    Args:
        gateway_should_fail: Configure gateway to fail
        db_should_fail: Configure database to fail
        email_should_fail: Configure email to fail
        
    Returns:
        Dictionary with gateway, database, email, and logger mocks
    """
    return {
        "gateway": MockPaymentGateway(),
        "database": MockDatabase(should_fail=db_should_fail),
        "email": MockEmailService(should_fail=email_should_fail),
        "logger": MockLogger()
    }


def reset_all_mocks(deps: Dict[str, Any]) -> None:
    """Reset all mocks to clean state."""
    deps["gateway"].reset()
    deps["database"].reset()
    deps["email"].reset()
    deps["logger"].reset()

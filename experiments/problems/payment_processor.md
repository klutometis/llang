# Problem 2: Payment Processor with Refund Support

## Description

Build a payment processing function that charges a credit card via an external payment API (Stripe-like), records the transaction in a database, sends a receipt email, and supports full/partial refunds with idempotency protection.

## Inputs

### For `process_payment`:
- **amount**: Amount to charge in cents (positive integer, min: 50, max: 10000000)
- **currency**: Currency code (string, must be "USD", "EUR", or "GBP")
- **card_token**: Payment token from card tokenization (string, pattern: `^tok_[a-zA-Z0-9]{24}$`)
- **customer_email**: Email for receipt (string, valid email format)
- **idempotency_key**: Unique key to prevent duplicate charges (string, UUID format)
- **description**: Optional payment description (string, max 500 chars)

### For `process_refund`:
- **transaction_id**: Original transaction ID (string, UUID format)
- **amount**: Amount to refund in cents (positive integer, <= original amount)
- **reason**: Refund reason (string, one of: "duplicate", "fraudulent", "requested_by_customer")
- **idempotency_key**: Unique key to prevent duplicate refunds (string, UUID format)

## Outputs

### `process_payment` returns:
```python
{
    "transaction_id": str,      # UUID
    "amount": int,              # Amount charged
    "currency": str,            # Currency code
    "status": str,              # "succeeded" | "failed"
    "payment_gateway_id": str,  # External API charge ID
    "timestamp": str            # ISO 8601 timestamp
}
```

### `process_refund` returns:
```python
{
    "refund_id": str,           # UUID
    "transaction_id": str,      # Original transaction
    "amount": int,              # Amount refunded
    "status": str,              # "succeeded" | "failed"
    "timestamp": str            # ISO 8601 timestamp
}
```

## Side Effects

### For `process_payment`:
1. **http.call** - `api.stripe.com` (POST /v1/charges)
2. **database.write** - `transactions` table
3. **email.send** - Receipt to customer
4. **logging.log** - Audit trail for compliance

### For `process_refund`:
1. **database.read** - `transactions` table (lookup original)
2. **http.call** - `api.stripe.com` (POST /v1/refunds)
3. **database.write** - `refunds` table
4. **database.update** - `transactions` table (update refunded amount)
5. **logging.log** - Audit trail

## Requirements

### `process_payment`:

**Validation:**
- Amount must be >= 50 cents (anti-fraud minimum)
- Amount must be <= 10,000,000 cents ($100k max)
- Currency must be USD, EUR, or GBP
- Card token must match pattern `^tok_[a-zA-Z0-9]{24}$`
- Email must be valid format
- Idempotency key must be UUID format
- Description if provided must be <= 500 characters

**Idempotency:**
- If idempotency_key was used before, return cached result (don't charge again)
- Cache successful charges for 24 hours

**Error Handling:**
- API timeout (30 seconds) → retry once with exponential backoff
- API failure → return error, don't save to database
- Database write failure → attempt API refund, return error
- Email send failure → log warning but don't fail transaction (email is non-critical)

**Transaction Guarantees:**
- If API succeeds but database fails → MUST refund via API
- No partial failures (atomicity)
- Log all steps for audit trail

### `process_refund`:

**Validation:**
- Transaction must exist in database
- Refund amount must be > 0
- Refund amount must be <= (original_amount - already_refunded_amount)
- Reason must be valid enum value
- Idempotency key must be UUID format

**Idempotency:**
- If idempotency_key was used before for same transaction, return cached result
- Cache successful refunds for 24 hours

**Error Handling:**
- Transaction not found → InvalidTransaction error
- Refund exceeds remaining amount → RefundExceedsOriginal error
- API failure → return error, don't save to database
- Database failure after API success → log critical alert (manual reconciliation needed)

**Transaction Guarantees:**
- Update original transaction's refunded_amount atomically
- Multiple partial refunds must be correctly tracked
- Cannot refund more than original amount (even across multiple refunds)

## Error Cases to Handle

### `process_payment`:
1. **InvalidAmount** - Amount < 50 or > 10,000,000
2. **InvalidCurrency** - Not USD/EUR/GBP
3. **InvalidCardToken** - Doesn't match pattern
4. **InvalidEmail** - Invalid format
5. **InvalidIdempotencyKey** - Not UUID format
6. **InvalidDescription** - > 500 chars
7. **DuplicateIdempotencyKey** - Already used (return cached result, not error)
8. **CardDeclined** - Payment gateway rejected card
9. **InsufficientFunds** - Not enough balance
10. **APITimeout** - Gateway didn't respond in time
11. **APIError** - Gateway returned error
12. **DatabaseError** - Failed to record transaction
13. **NetworkError** - Connection failed

### `process_refund`:
1. **InvalidTransactionId** - Not UUID format
2. **TransactionNotFound** - No such transaction in database
3. **InvalidAmount** - Amount <= 0
4. **RefundExceedsOriginal** - Refund amount > remaining refundable amount
5. **InvalidReason** - Not a valid enum value
6. **InvalidIdempotencyKey** - Not UUID format
7. **DuplicateIdempotencyKey** - Already used (return cached result)
8. **APIError** - Gateway refund failed
9. **DatabaseError** - Failed to record refund

## Test Cases

### `process_payment` Tests:

| Test Case | Amount | Currency | Token | Email | Expected Result |
|-----------|--------|----------|-------|-------|-----------------|
| **Success - USD** | 1000 | USD | tok_validtoken123456789012 | user@example.com | Success, transaction_id returned |
| **Success - EUR** | 5000 | EUR | tok_validtoken123456789012 | user@example.com | Success, transaction_id returned |
| **Amount too low** | 25 | USD | tok_validtoken123456789012 | user@example.com | InvalidAmount error |
| **Amount too high** | 10000001 | USD | tok_validtoken123456789012 | user@example.com | InvalidAmount error |
| **Invalid currency** | 1000 | JPY | tok_validtoken123456789012 | user@example.com | InvalidCurrency error |
| **Invalid token format** | 1000 | USD | invalid_token | user@example.com | InvalidCardToken error |
| **Invalid email** | 1000 | USD | tok_validtoken123456789012 | not-an-email | InvalidEmail error |
| **Card declined** | 1000 | USD | tok_chargeDeclined12345678 | user@example.com | CardDeclined error |
| **Idempotency replay** | 1000 | USD | tok_validtoken123456789012 | user@example.com | Same key → returns cached result |
| **API timeout** | 1000 | USD | tok_timeout12345678901234 | user@example.com | APITimeout error (after retry) |

### `process_refund` Tests:

| Test Case | Transaction Exists | Refund Amount | Original Amount | Already Refunded | Expected Result |
|-----------|-------------------|---------------|-----------------|------------------|-----------------|
| **Full refund** | Yes | 1000 | 1000 | 0 | Success |
| **Partial refund** | Yes | 500 | 1000 | 0 | Success |
| **Second partial** | Yes | 300 | 1000 | 500 | Success (total: 800) |
| **Exceeds original** | Yes | 600 | 1000 | 500 | RefundExceedsOriginal error |
| **Transaction not found** | No | 500 | - | - | TransactionNotFound error |
| **Invalid amount** | Yes | 0 | 1000 | 0 | InvalidAmount error |
| **Negative amount** | Yes | -100 | 1000 | 0 | InvalidAmount error |

## Edge Cases to Consider

### Concurrency:
- Two requests with same idempotency key arrive simultaneously
- Multiple partial refunds happening concurrently
- Race condition: refund before payment fully committed

### Failure Modes:
- API succeeds, database write fails (CRITICAL: must refund)
- Database succeeds, API fails (easier: just don't save)
- Email fails (should NOT fail transaction)
- Network partition during API call (timeout handling)

### Data Integrity:
- Sum of all refunds must never exceed original amount
- Transaction states must be consistent
- Audit log must capture all operations

### Security:
- Card token validation (prevent injection)
- Email validation (prevent header injection)
- Amount limits (anti-fraud)
- Idempotency keys prevent replay attacks

## Success Criteria

**Correctness:**
- ✅ All validation rules enforced
- ✅ Idempotency works correctly
- ✅ Transaction atomicity maintained
- ✅ Refunds tracked accurately
- ✅ All error cases handled

**Robustness:**
- ✅ Handles API timeouts gracefully
- ✅ Rolls back on failure
- ✅ Audit logging comprehensive
- ✅ No money leaks (charges without records or vice versa)

**Code Quality:**
- ✅ Clear error messages
- ✅ Proper type hints
- ✅ Comprehensive test coverage
- ✅ Side effects documented
- ✅ Transaction boundaries clear

## Expected Complexity

This problem is **significantly harder** than compound interest because:

1. **10+ error cases** vs 3-4 in Problem 1
2. **4+ side effects** vs 0 in Problem 1
3. **Transaction semantics** (atomicity, rollback)
4. **Idempotency** (stateful duplicate detection)
5. **Multi-step workflow** (API → DB → Email)
6. **Concurrency concerns** (race conditions)
7. **Critical correctness** (money handling)

**Prediction:** Baseline implementation will likely miss:
- Idempotency handling
- Rollback on database failure
- Some error cases (timeout, network errors)
- Audit logging
- Refund amount validation edge cases

**Spec-first should catch all of these** through explicit enumeration in the specification.

---

**Next Steps:**
1. Generate baseline implementation (direct from this problem description)
2. Write `.llang` spec (forcing explicit thinking about all cases)
3. Generate spec-first implementation (from the spec)
4. Compare results and measure improvements

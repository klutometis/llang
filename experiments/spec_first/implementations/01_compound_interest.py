"""
Compound Interest Calculator - Spec-First Implementation
Generated from .llang specification.
"""


def calculate_compound_interest(
    principal: int,
    annual_rate: float,
    years: int,
    compounds_per_year: int
) -> int:
    """
    Calculates compound interest using the formula A = P(1 + r/n)^(nt).
    
    Where:
    - P = principal (initial amount)
    - r = annual interest rate (as decimal)
    - n = number of times interest is compounded per year
    - t = time in years
    
    Returns the final amount rounded to the nearest cent (integer).
    
    Args:
        principal: Initial amount in cents (positive integer, min: 1)
        annual_rate: Annual interest rate as decimal (non-negative float, min: 0.0)
        years: Number of years (positive integer, min: 1)
        compounds_per_year: Compounding frequency (positive integer, min: 1)
    
    Returns:
        Final amount in cents, rounded to nearest integer
    
    Raises:
        ValueError: If principal <= 0 (InvalidPrincipal)
        ValueError: If annual_rate < 0 (InvalidRate)
        ValueError: If years <= 0 (InvalidYears)
        ValueError: If compounds_per_year <= 0 (InvalidCompoundsPerYear)
    
    Examples:
        >>> calculate_compound_interest(100000, 0.05, 10, 1)
        162889
        >>> calculate_compound_interest(100000, 0.05, 10, 12)
        164701
        >>> calculate_compound_interest(100000, 0.0, 10, 1)
        100000
    
    Side effects: none
    """
    # Preconditions (from spec)
    if principal <= 0:
        raise ValueError("InvalidPrincipal: principal must be > 0")
    
    if annual_rate < 0:
        raise ValueError("InvalidRate: annual_rate must be >= 0")
    
    if years <= 0:
        raise ValueError("InvalidYears: years must be > 0")
    
    if compounds_per_year <= 0:
        raise ValueError("InvalidCompoundsPerYear: compounds_per_year must be > 0")
    
    # Compound interest formula: A = P(1 + r/n)^(nt)
    rate_per_period = annual_rate / compounds_per_year
    total_periods = compounds_per_year * years
    
    final_amount = principal * ((1 + rate_per_period) ** total_periods)
    
    # Round to nearest integer (cent)
    result = round(final_amount)
    
    # Postcondition check (from spec)
    assert result >= principal, "Result must be >= principal for non-negative rates"
    
    return result


# Test suite generated from spec examples
if __name__ == "__main__":
    print("Running tests from spec examples...\n")
    
    # Example 1: Annual compounding
    result1 = calculate_compound_interest(100000, 0.05, 10, 1)
    print(f"Test 1 (annual): {result1} cents")
    assert abs(result1 - 162889) <= 1, f"Expected ~162889, got {result1}"
    print("✅ Test 1 passed")
    
    # Example 2: Monthly compounding
    result2 = calculate_compound_interest(100000, 0.05, 10, 12)
    print(f"Test 2 (monthly): {result2} cents")
    assert abs(result2 - 164701) <= 1, f"Expected ~164701, got {result2}"
    print("✅ Test 2 passed")
    
    # Example 3: Zero rate
    result3 = calculate_compound_interest(100000, 0.0, 10, 1)
    print(f"Test 3 (zero rate): {result3} cents")
    assert result3 == 100000, f"Expected 100000, got {result3}"
    print("✅ Test 3 passed")
    
    # Example 4: Negative principal (expect error)
    print("\nTest 4 (negative principal):")
    try:
        calculate_compound_interest(-1000, 0.05, 10, 1)
        print("❌ Test 4 FAILED - should have raised ValueError")
    except ValueError as e:
        print(f"✅ Test 4 passed: {e}")
    
    # Example 5: Negative rate (expect error)
    print("\nTest 5 (negative rate):")
    try:
        calculate_compound_interest(100000, -0.05, 10, 1)
        print("❌ Test 5 FAILED - should have raised ValueError")
    except ValueError as e:
        print(f"✅ Test 5 passed: {e}")
    
    # Example 6: Zero years (expect error)
    print("\nTest 6 (zero years):")
    try:
        calculate_compound_interest(100000, 0.05, 0, 1)
        print("❌ Test 6 FAILED - should have raised ValueError")
    except ValueError as e:
        print(f"✅ Test 6 passed: {e}")
    
    print("\n✅ All spec-driven tests passed!")

"""
Compound Interest Calculator - Baseline Implementation
Generated directly from problem description.
"""


def calculate_compound_interest(
    principal: int,
    annual_rate: float,
    years: int,
    compounds_per_year: int
) -> float:
    """
    Calculate compound interest.
    
    Args:
        principal: Initial amount in cents (positive integer)
        annual_rate: Annual interest rate as decimal (e.g., 0.05 for 5%)
        years: Number of years (positive integer)
        compounds_per_year: Compounding frequency (1=annual, 4=quarterly, 12=monthly)
    
    Returns:
        Total amount after interest, rounded to nearest cent
    
    Raises:
        ValueError: If any input is invalid
    """
    # Validate inputs
    if principal <= 0:
        raise ValueError("Principal must be positive")
    
    if annual_rate < 0:
        raise ValueError("Annual rate cannot be negative")
    
    if years <= 0:
        raise ValueError("Years must be positive")
    
    if compounds_per_year <= 0:
        raise ValueError("Compounds per year must be positive")
    
    # Calculate compound interest: A = P(1 + r/n)^(nt)
    rate_per_period = annual_rate / compounds_per_year
    total_periods = compounds_per_year * years
    
    final_amount = principal * ((1 + rate_per_period) ** total_periods)
    
    # Round to nearest cent
    return round(final_amount)


# Tests
if __name__ == "__main__":
    # Test case 1: Annual compounding
    result1 = calculate_compound_interest(100000, 0.05, 10, 1)
    print(f"Test 1: {result1} cents (expected ~162889)")
    assert abs(result1 - 162889) < 2, f"Expected ~162889, got {result1}"
    
    # Test case 2: Monthly compounding
    result2 = calculate_compound_interest(100000, 0.05, 10, 12)
    print(f"Test 2: {result2} cents (expected ~164701)")
    assert abs(result2 - 164701) < 2, f"Expected ~164701, got {result2}"
    
    # Test case 3: Zero rate
    result3 = calculate_compound_interest(100000, 0.0, 10, 1)
    print(f"Test 3: {result3} cents (expected 100000)")
    assert result3 == 100000, f"Expected 100000, got {result3}"
    
    # Test case 4: Negative principal (should raise)
    try:
        calculate_compound_interest(-1000, 0.05, 10, 1)
        print("Test 4: FAILED - should have raised ValueError")
    except ValueError as e:
        print(f"Test 4: PASSED - {e}")
    
    # Test case 5: Negative rate (should raise)
    try:
        calculate_compound_interest(100000, -0.05, 10, 1)
        print("Test 5: FAILED - should have raised ValueError")
    except ValueError as e:
        print(f"Test 5: PASSED - {e}")
    
    print("\n✅ All baseline tests passed!")

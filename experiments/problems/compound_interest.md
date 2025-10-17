# Problem 1: Calculate Compound Interest

## Description

Write a function that calculates compound interest.

## Inputs

- **principal**: Initial amount in cents (positive integer)
- **annual_rate**: Annual interest rate as decimal (e.g., 0.05 for 5%)
- **years**: Number of years (positive integer)
- **compounds_per_year**: Compounding frequency (1=annual, 4=quarterly, 12=monthly)

## Output

- **final_amount**: Total amount after interest, rounded to nearest cent (float)

## Requirements

- Reject negative or zero principal (raise ValueError)
- Reject negative rates (raise ValueError)
- Reject negative or zero years (raise ValueError)
- Reject invalid compounds_per_year (must be positive integer)
- Use standard compound interest formula: A = P(1 + r/n)^(nt)
  - P = principal
  - r = annual rate
  - n = compounds per year
  - t = time in years

## Test Cases

| Principal | Rate | Years | Compounds/Year | Expected Result |
|-----------|------|-------|----------------|-----------------|
| 100000 | 0.05 | 10 | 1 | 162889 cents (~$1628.89) |
| 100000 | 0.05 | 10 | 12 | 164701 cents (~$1647.01) |
| -1000 | 0.05 | 10 | 1 | ValueError |
| 100000 | -0.05 | 10 | 1 | ValueError |
| 100000 | 0.05 | 0 | 1 | ValueError |

## Edge Cases to Consider

- Zero rate (valid: means no growth)
- Very large numbers
- Fractional cents in intermediate calculations

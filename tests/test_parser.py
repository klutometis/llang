"""Tests for markdown parser."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from llang.parser.markdown import MarkdownParser
from llang.ast.nodes import FunctionSpec, Type, Effect, Example


def test_parse_charge_card():
    """Test parsing the charge_card example."""
    parser = MarkdownParser()
    
    example_path = Path(__file__).parent.parent / "examples" / "charge_card.llang"
    spec = parser.parse_file(str(example_path))
    
    # Check function name
    assert spec.name == "charge_credit_card"
    
    # Check input schema
    assert "amount" in spec.input_schema.fields
    assert "card_token" in spec.input_schema.fields
    assert "idempotency_key" in spec.input_schema.fields
    
    amount_type = spec.input_schema.fields["amount"]
    assert amount_type.name == "Integer"
    assert amount_type.constraints is not None
    assert amount_type.constraints.get("min") == 1
    assert amount_type.constraints.get("max") == 1000000
    
    # Check output type
    assert spec.output_schema.name == "Result"
    assert spec.output_schema.params is not None
    assert len(spec.output_schema.params) == 2
    assert spec.output_schema.params[0].name == "PaymentConfirmation"
    assert spec.output_schema.params[1].name == "PaymentError"
    
    # Check side effects
    assert len(spec.side_effects) == 2
    assert spec.side_effects[0].category == "http"
    assert spec.side_effects[0].action == "call"
    assert spec.side_effects[0].target == "api.stripe.com"
    assert spec.side_effects[1].category == "database"
    assert spec.side_effects[1].action == "write"
    assert spec.side_effects[1].target == "payments"
    
    # Check preconditions
    assert len(spec.preconditions) >= 1
    
    # Check examples
    assert len(spec.examples) == 2
    
    first_example = spec.examples[0]
    assert first_example.input["amount"] == 1000
    assert first_example.input["card_token"] == "tok_visa"
    assert first_example.expectation["type"] == "Ok"
    
    second_example = spec.examples[1]
    assert second_example.input["amount"] == -100
    assert second_example.expectation["type"] == "Err"
    assert second_example.expectation.get("variant") == "InvalidAmount"
    
    # Check documentation
    assert spec.documentation is not None
    assert "Stripe" in spec.documentation
    
    print("✅ charge_card.llang parsed successfully!")
    print(f"\nParsed spec:\n{spec}")


def test_parse_simple_function():
    """Test parsing a simple function."""
    content = """
function add

input:
  a: Integer
  b: Integer

output: Integer

requires:
  - a > 0
  - b > 0

examples:
  - input: {a: 1, b: 2}
    output: 3
    expect: Ok
"""
    
    parser = MarkdownParser()
    spec = parser.parse(content)
    
    assert spec.name == "add"
    assert len(spec.input_schema.fields) == 2
    assert spec.output_schema.name == "Integer"
    assert len(spec.preconditions) == 2
    assert len(spec.examples) == 1
    
    print("✅ Simple function parsed successfully!")


if __name__ == "__main__":
    test_parse_charge_card()
    test_parse_simple_function()
    print("\n✅ All parser tests passed!")

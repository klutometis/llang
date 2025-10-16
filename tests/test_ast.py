"""Tests for AST node construction and representation."""

import sys
from pathlib import Path

# Add src to path for testing
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from llang.ast import FunctionSpec, Type, Expr, Effect, Example, Schema


def test_type_basic():
    """Test basic type construction."""
    t = Type(name="Integer")
    assert t.name == "Integer"
    assert str(t) == "Integer"


def test_type_with_constraints():
    """Test type with constraints."""
    t = Type(name="Integer", constraints={"min": 0, "max": 100})
    assert "min=0" in str(t)
    assert "max=100" in str(t)


def test_type_generic():
    """Test generic types."""
    t = Type(name="List", params=[Type(name="String")])
    assert "List<String>" in str(t)


def test_type_result():
    """Test Result type."""
    t = Type(
        name="Result",
        params=[
            Type(name="PaymentConfirmation"),
            Type(name="PaymentError")
        ]
    )
    assert "Result<PaymentConfirmation, PaymentError>" in str(t)


def test_expr_var():
    """Test variable expression."""
    e = Expr(kind="var", name="amount")
    assert e.kind == "var"
    assert e.name == "amount"
    assert "amount" in str(e)


def test_expr_compare():
    """Test comparison expression."""
    e = Expr(
        kind="compare",
        op=">",
        left=Expr(kind="var", name="amount"),
        right=Expr(kind="const", value=0)
    )
    assert e.kind == "compare"
    assert e.op == ">"
    assert ">" in str(e)


def test_effect_basic():
    """Test side effect construction."""
    eff = Effect(category="database", action="write", target="users")
    assert eff.category == "database"
    assert eff.action == "write"
    assert eff.target == "users"
    assert "database.write users" in str(eff)


def test_effect_with_attrs():
    """Test effect with attributes."""
    eff = Effect(
        category="http",
        action="call",
        target="api.stripe.com",
        attrs={"method": "POST", "timeout": 30}
    )
    assert eff.attrs["method"] == "POST"
    assert "POST" in str(eff)


def test_example_basic():
    """Test example construction."""
    ex = Example(
        input={"amount": 1000, "card_token": "tok_visa"},
        output={"id": "ch_123", "amount": 1000},
        expectation={"type": "Ok"}
    )
    assert ex.input["amount"] == 1000
    assert ex.expectation["type"] == "Ok"


def test_schema():
    """Test schema construction."""
    schema = Schema(fields={
        "amount": Type(name="Integer", constraints={"min": 1}),
        "card_token": Type(name="String")
    })
    assert "amount" in schema.fields
    assert "card_token" in schema.fields


def test_function_spec():
    """Test complete function spec construction."""
    spec = FunctionSpec(
        spec_version="0.1",
        name="charge_credit_card",
        input_schema=Schema(fields={
            "amount": Type(name="Integer", constraints={"min": 1}),
            "card_token": Type(name="String")
        }),
        output_schema=Type(
            name="Result",
            params=[
                Type(name="PaymentConfirmation"),
                Type(name="PaymentError")
            ]
        ),
        side_effects=[
            Effect(category="http", action="call", target="api.stripe.com"),
            Effect(category="database", action="write", target="payments")
        ],
        preconditions=[
            Expr(
                kind="compare",
                op=">",
                left=Expr(kind="var", name="amount"),
                right=Expr(kind="const", value=0)
            )
        ],
        postconditions=[],
        examples=[
            Example(
                input={"amount": 1000, "card_token": "tok_visa"},
                output={"id": "ch_123", "amount": 1000},
                expectation={"type": "Ok"}
            )
        ],
        documentation="Charges a credit card via Stripe API."
    )
    
    assert spec.name == "charge_credit_card"
    assert spec.spec_version == "0.1"
    assert len(spec.side_effects) == 2
    assert len(spec.preconditions) == 1
    assert len(spec.examples) == 1
    assert "charge_credit_card" in str(spec)


if __name__ == "__main__":
    # Run tests manually
    test_type_basic()
    test_type_with_constraints()
    test_type_generic()
    test_type_result()
    test_expr_var()
    test_expr_compare()
    test_effect_basic()
    test_effect_with_attrs()
    test_example_basic()
    test_schema()
    test_function_spec()
    print("✅ All AST tests passed!")

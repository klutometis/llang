"""
Lambda Lang AST Node Definitions

This module defines the Abstract Syntax Tree structure for Lambda Lang v0.1.
All parsers (markdown, JSON, S-expr) must produce these structures.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Literal


@dataclass
class Type:
    """Type definition with optional constraints.
    
    Examples:
        Type(name="Integer", constraints={"min": 0, "max": 100})
        Type(name="List", params=[Type(name="String")])
        Type(name="Result", params=[Type(name="User"), Type(name="Error")])
    """
    name: str  # "Integer", "String", "List", "Result", "User"
    params: Optional[List['Type']] = None  # Generics: List<User>
    optional: bool = False
    constraints: Optional[Dict[str, Any]] = None  # {"min": 0}, {"pattern": "^tok_"}
    
    def __repr__(self) -> str:
        parts = [self.name]
        if self.params:
            param_strs = ", ".join(str(p) for p in self.params)
            parts[0] = f"{self.name}<{param_strs}>"
        if self.optional:
            parts[0] = f"Optional<{parts[0]}>"
        if self.constraints:
            constraint_str = ", ".join(f"{k}={v}" for k, v in self.constraints.items())
            parts.append(f"({constraint_str})")
        return "".join(parts)


@dataclass
class Expr:
    """Structured expression for conditions (NOT strings).
    
    Examples:
        Expr(kind="var", name="amount")
        Expr(kind="const", value=0)
        Expr(kind="compare", op=">", left=Expr(...), right=Expr(...))
        Expr(kind="and", left=Expr(...), right=Expr(...))
    """
    kind: Literal["var", "const", "compare", "and", "or", "not", "call"]
    
    # Fields vary by kind:
    name: Optional[str] = None           # var: variable name
    value: Optional[Any] = None          # const: literal value
    op: Optional[str] = None             # compare: ">", "<", "==", etc.
    left: Optional['Expr'] = None        # compare, and, or: left operand
    right: Optional['Expr'] = None       # compare, and, or: right operand
    operand: Optional['Expr'] = None     # not: single operand
    func: Optional[str] = None           # call: function name
    args: Optional[List['Expr']] = None  # call: arguments
    
    def __repr__(self) -> str:
        if self.kind == "var":
            return f"Var({self.name})"
        elif self.kind == "const":
            return f"Const({self.value!r})"
        elif self.kind == "compare":
            return f"({self.left} {self.op} {self.right})"
        elif self.kind in ("and", "or"):
            return f"({self.left} {self.kind} {self.right})"
        elif self.kind == "not":
            return f"(not {self.operand})"
        elif self.kind == "call":
            args_str = ", ".join(str(a) for a in (self.args or []))
            return f"{self.func}({args_str})"
        return f"Expr({self.kind})"


@dataclass
class Effect:
    """Structured side effect declaration.
    
    Examples:
        Effect(category="database", action="write", target="users")
        Effect(category="http", action="call", target="api.stripe.com",
               attrs={"method": "POST", "timeout": 30})
    """
    category: str  # "database", "http", "file", "crypto", "logging"
    action: str    # "read", "write", "call", "generate"
    target: Optional[str] = None  # "users", "api.stripe.com", "/var/log/"
    attrs: Optional[Dict[str, Any]] = None  # {"method": "POST", "timeout": 30}
    
    def __repr__(self) -> str:
        parts = [f"{self.category}.{self.action}"]
        if self.target:
            parts.append(f" {self.target}")
        if self.attrs:
            attrs_str = ", ".join(f"{k}={v}" for k, v in self.attrs.items())
            parts.append(f" ({attrs_str})")
        return "".join(parts)


@dataclass
class Example:
    """Test case with execution metadata.
    
    Examples:
        Example(
            input={"amount": 1000, "card_token": "tok_visa"},
            output={"id": "ch_123", "amount": 1000},
            expectation={"type": "Ok"}
        )
    """
    input: Dict[str, Any]
    output: Any
    expectation: Dict[str, Any] = field(default_factory=lambda: {"type": "Ok"})
    # expectation: {"type": "Ok"} | {"type": "Err", "variant": "InvalidAmount"}
    compare: Literal["exact", "approx", "subset", "superset"] = "exact"
    tolerance: Optional[float] = None  # For approx comparisons
    
    def __repr__(self) -> str:
        return f"Example(input={self.input}, output={self.output}, expect={self.expectation['type']})"


@dataclass
class Schema:
    """Input/output schema."""
    fields: Dict[str, Type]
    
    def __repr__(self) -> str:
        field_strs = [f"{name}: {typ}" for name, typ in self.fields.items()]
        return "{" + ", ".join(field_strs) + "}"


@dataclass
class FunctionSpec:
    """The complete Lambda Lang specification.
    
    This is the canonical AST that all parsers must produce.
    """
    spec_version: str  # "0.1"
    name: str
    input_schema: Schema
    output_schema: Type
    side_effects: List[Effect]
    preconditions: List[Expr]
    postconditions: List[Expr]
    examples: List[Example]
    documentation: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __repr__(self) -> str:
        return (
            f"FunctionSpec(\n"
            f"  name={self.name}\n"
            f"  input={self.input_schema}\n"
            f"  output={self.output_schema}\n"
            f"  effects={len(self.side_effects)}\n"
            f"  examples={len(self.examples)}\n"
            f")"
        )

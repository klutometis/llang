# Lambda Lang v0.1 Specification

**Version:** 0.1.0  
**Status:** Implementation Ready  
**Last Updated:** 2025-10-16

## Vision Statement

Lambda Lang is a **language-agnostic specification format** for describing function contracts. It enables:

1. **Better LLM-generated code** - Structured thinking produces more correct implementations
2. **Reviewable plans** - (Optional) Human review of intent before implementation
3. **Cross-language contracts** - One spec → multiple target languages

**Core hypothesis:** `Problem → LLM→Spec → LLM→Code` produces better results than `Problem → LLM→Code` directly.

The spec acts as a **structured thinking step** that forces the LLM to clarify:
- What inputs/outputs are needed
- What side effects occur
- What constraints must hold
- What test cases demonstrate correctness

This clarity should translate into better final implementation.

---

## Design Principles

### 1. Spec-First, Implementation-Agnostic
Lambda Lang describes **WHAT** a function does, not **HOW**. No implementation details in specs.

### 2. Explicit Over Implicit
All inputs, outputs, side effects, and constraints must be declared. No surprises.

### 3. LLM-Optimized, Human-Readable
Specs should help LLMs think clearly while remaining human-reviewable. The format guides structured thinking without imposing cognitive load.

### 4. Fail Fast, Fail Clear
Invalid specs should be caught at parse time with clear error messages.

### 5. Evidence-Based Design
Features are added only when validated by empirical data, not theoretical elegance.

---

## Primary Syntax: Markdown-Adjacent

**Rationale:** Natural expression for both humans and LLMs. Avoids JSON verbosity and Lisp unfamiliarity while maintaining rigor.

**Philosophy:** Rigid enough for unambiguous parsing, flexible enough for natural expression. Avoids Sapir-Whorf constraint effects of overly rigid formats.

### Complete Example

```claude-lang
function charge_credit_card

input:
  amount: Integer (min: 1, max: 1000000)
  card_token: String (pattern: ^tok_[a-zA-Z0-9]+$)
  idempotency_key: String

output: Result<PaymentConfirmation, PaymentError>

side_effects:
  - http.call api.stripe.com
  - database.write payments

requires:
  - amount > 0
  - amount <= 1000000
  - card_token matches /^tok_/

ensures:
  - on Ok: result.amount == amount
  - on Err: database unchanged

examples:
  - input: {amount: 1000, card_token: "tok_visa", idempotency_key: "abc123"}
    output: {id: "ch_123", amount: 1000, status: "succeeded"}
    expect: Ok
    
  - input: {amount: -100, card_token: "tok_visa", idempotency_key: "abc123"}
    output: null
    expect: Err(InvalidAmount)

documentation: |
  Charges a credit card via Stripe API. Uses idempotency keys to 
  prevent duplicate charges. Returns confirmation on success or 
  detailed error on failure.
```

### Syntax Features

**Permissive Input:**
```claude-lang
# All of these are valid:
requires:
  - amount > 0
  
requires: amount > 0

requires:
  amount > 0
```

**Canonical Output:** Parser always produces the same AST regardless of input style.

**Clear Constraints:**
```claude-lang
# Inline constraints
amount: Integer (min: 1, max: 100)

# Pattern matching
token: String (pattern: ^tok_\w+$)

# Optional fields
user_id: Optional<String>
```

---

## Canonical AST (Internal Representation)

All syntaxes (markdown, JSON, S-expr) parse to this structure.

### Core Data Types

```python
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Literal
from enum import Enum

@dataclass
class Type:
    """Type definition with optional constraints."""
    name: str  # "Integer", "String", "List", "Result", "User"
    params: Optional[List['Type']] = None  # Generics: List<User>
    optional: bool = False
    constraints: Optional[Dict[str, Any]] = None  # {"min": 0}, {"pattern": "^tok_"}

@dataclass  
class Expr:
    """Structured expression for conditions (NOT strings)."""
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

@dataclass
class Effect:
    """Structured side effect declaration."""
    category: str  # "database", "http", "file", "crypto", "logging"
    action: str    # "read", "write", "call", "generate"
    target: Optional[str] = None  # "users", "api.stripe.com", "/var/log/"
    attrs: Optional[Dict[str, Any]] = None  # {"method": "POST", "timeout": 30}

@dataclass
class Example:
    """Test case with execution metadata."""
    input: Dict[str, Any]
    output: Any
    expectation: Dict[str, Any] = field(default_factory=lambda: {"type": "Ok"})
    # expectation: {"type": "Ok"} | {"type": "Err", "variant": "InvalidAmount"}
    compare: Literal["exact", "approx", "subset", "superset"] = "exact"
    tolerance: Optional[float] = None  # For approx comparisons

@dataclass
class Schema:
    """Input/output schema."""
    fields: Dict[str, Type]

@dataclass
class FunctionSpec:
    """The complete Lambda Lang specification."""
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
```

### Parser Flow

```
Markdown Input → Lexer → Parser → AST → Validator → FunctionSpec
     ↓                                                    ↓
JSON Input ──────────────────────────────────────→ FunctionSpec
     ↓                                                    ↓
S-expr Input ─────────────────────────────────────→ FunctionSpec
```

All three formats produce identical `FunctionSpec` objects.

---

## Type System (v0.1 - Minimal)

### Primitives
- `Integer` - Whole numbers
- `Float` - Decimal numbers  
- `String` - Text
- `Boolean` - true/false

### Containers
- `List<T>` - Ordered collection
- `Map<K,V>` - Key-value mapping
- `Optional<T>` - May be present or absent

### Product Types
- Records/Structs with named fields
- Example: `User {id: String, email: String, age: Integer}`

### Sum Types (v0.1: Result only)
- `Result<T, E>` - Success or failure

### Constraints (Optional)
```python
Type(name="Integer", constraints={"min": 0, "max": 100})
Type(name="String", constraints={"pattern": "^tok_[a-zA-Z0-9]+$", "minLength": 5})
Type(name="List", params=[Type(name="Integer")], constraints={"minLength": 1})
```

### Explicitly Deferred to v0.2+
- Generic functions
- Arbitrary union types
- Intersection types
- Refinement types
- Dependent types

---

## Side Effect System

### Categories

| Category | Actions | Examples |
|----------|---------|----------|
| `database` | read, write, delete | `database.write users` |
| `http` | call | `http.call api.stripe.com` |
| `file` | read, write, delete | `file.write /var/log/app.log` |
| `crypto` | generate, sign, verify | `crypto.generate random_bytes` |
| `logging` | log | `logging.log audit` |

### Syntax

**Markdown:**
```claude-lang
side_effects:
  - database.write users
  - http.call api.stripe.com (method: POST, timeout: 30)
```

**AST:**
```python
Effect(category="database", action="write", target="users")
Effect(category="http", action="call", target="api.stripe.com", 
       attrs={"method": "POST", "timeout": 30})
```

### Why Explicit Effects Matter

1. **Security Review** - Audit what functions can do
2. **Testing** - Mock effects in unit tests
3. **Deployment** - Enforce policies (e.g., no prod DB writes from staging)
4. **Documentation** - Understand function scope at a glance

---

## Conditions (Preconditions & Postconditions)

### Preconditions (`requires`)
Conditions that must be true BEFORE function executes.

```claude-lang
requires:
  - amount > 0
  - amount <= 1000000
  - card_token matches /^tok_/
  - user.age >= 18
```

### Postconditions (`ensures`)
Conditions that must be true AFTER function executes.

```claude-lang
ensures:
  - result.id != null
  - result.amount == amount
  - on Ok: database.payments contains result.id
  - on Err: database unchanged
```

### Compilation Strategies

**Option 1: Assertions (development)**
```python
assert amount > 0, "Precondition failed: amount > 0"
```

**Option 2: Result returns (production)**
```python
if not (amount > 0):
    return Err(PreconditionViolation("amount > 0"))
```

**Option 3: Configurable**
```bash
llang transpile --preconditions=assert  # Dev mode
llang transpile --preconditions=return  # Prod mode
llang transpile --preconditions=skip    # Performance mode
```

---

## Examples & Test Generation

Examples serve as:
1. **Documentation** - Show how to use the function
2. **Tests** - Automatically converted to unit tests
3. **Validation** - Verify transpiled code correctness

### Complete Example Specification

```claude-lang
examples:
  - name: "successful charge"
    input: {amount: 1000, card_token: "tok_visa", idempotency_key: "abc"}
    output: {id: "ch_123", amount: 1000, status: "succeeded"}
    expect: Ok
    compare: exact
    
  - name: "negative amount rejected"
    input: {amount: -100, card_token: "tok_visa", idempotency_key: "abc"}
    output: null
    expect: Err(InvalidAmount)
    compare: exact
    
  - name: "approximate calculation"
    input: {principal: 1000, rate: 0.05, years: 10}
    output: 1628.89
    expect: Ok
    compare: approx
    tolerance: 0.01
```

### Generated Test (Python + pytest)

```python
def test_successful_charge():
    result = charge_credit_card(
        amount=1000,
        card_token="tok_visa",
        idempotency_key="abc"
    )
    assert result.is_ok()
    assert result.unwrap() == {
        "id": "ch_123",
        "amount": 1000,
        "status": "succeeded"
    }

def test_negative_amount_rejected():
    result = charge_credit_card(
        amount=-100,
        card_token="tok_visa",
        idempotency_key="abc"
    )
    assert result.is_err()
    assert isinstance(result.unwrap_err(), InvalidAmount)
```

---

## Transpilation Strategy

### Target: Python (v0.1)

**Input:** Lambda Lang spec (markdown or JSON)

**Output:**
1. Type-hinted function signature
2. Precondition checks (configurable)
3. Function body stub with NotImplementedError
4. Postcondition checks (configurable)
5. pytest test suite from examples

**Example Output (Step 3 of 4):**

```python
from typing import Union
from dataclasses import dataclass

@dataclass
class PaymentConfirmation:
    id: str
    amount: int
    status: str

@dataclass  
class PaymentError:
    message: str
    code: str

# Result type implementation
class Result:
    ...

def charge_credit_card(
    amount: int,
    card_token: str,
    idempotency_key: str
) -> Result[PaymentConfirmation, PaymentError]:
    """
    Charges a credit card via Stripe API.
    
    Side effects:
    - http.call api.stripe.com
    - database.write payments
    """
    # Preconditions
    assert amount > 0, "amount must be positive"
    assert amount <= 1000000, "amount must be <= 1000000"
    assert re.match(r'^tok_', card_token), "card_token must start with tok_"
    
    # TODO: Implement function logic
    raise NotImplementedError("Implement charge_credit_card")
    
    # Postconditions will be checked by tests
```

**Complete Flow:**
```
1. Problem (natural language)
   ↓
2. LLM + SPEC.md → .llang spec
   ↓
3. Transpiler → Scaffold (above)
   ↓
4. LLM reads (.llang spec + scaffold) → Final implementation
```

The scaffold provides:
- ✅ Type structure
- ✅ Test suite (immediate feedback)
- ✅ Clear implementation target

The LLM then generates the actual function body with all context available.

### Future Targets (v0.2+)
- TypeScript/JavaScript
- Kotlin/Java
- Rust
- Go

---

## 4-Week Validation Roadmap

### Week 1: Phase 0 - Spec Quality Validation

**Goal:** Validate that hand-written specs are clear and complete enough to guide LLM implementation.

**Tasks:**
1. Hand-write 10 Lambda Lang specs (markdown syntax):
   - 2 pure functions
   - 3 database operations
   - 2 API calls
   - 2 file operations
   - 1 complex multi-effect function

2. Manual validation checklist for each spec:
   - ✅ All inputs/outputs clearly defined
   - ✅ Side effects explicitly listed
   - ✅ Examples cover success + failure cases
   - ✅ Constraints are testable
   - ✅ Spec is unambiguous

3. Initial LLM test (manual):
   - Give spec to 2 LLMs (Claude, GPT-4)
   - Ask: "Implement this function"
   - Measure: Does implementation match spec?

4. Qualitative assessment:
   - Are specs actually clearer than natural language?
   - Do they force better thinking?
   - Are they too verbose or just right?

**Success Criteria:**
- ✅ All 10 specs are unambiguous and complete
- ✅ LLMs can generate plausible implementations from specs
- ✅ Specs feel like they add value (not just bureaucracy)

**Decision Point:** If specs are unclear or too complex, simplify syntax before Week 2.

---

### Week 2: Core Implementation

**Goal:** Working markdown → Python pipeline.

**Deliverables:**

```
llang/
├── src/llang/
│   ├── ast/
│   │   └── nodes.py              # AST dataclasses
│   ├── parser/
│   │   ├── markdown.py           # Markdown parser
│   │   └── json.py               # JSON parser
│   ├── transpiler/
│   │   └── python.py             # Python code generator
│   └── validator.py              # Spec validation
├── tests/
│   ├── test_parser.py
│   ├── test_transpiler.py
│   └── fixtures/                 # 10 example specs
└── examples/
    └── charge_credit_card.llang
```

**Acceptance Criteria:**
- ✅ All 10 Phase 0 specs parse successfully
- ✅ Generated Python code runs and passes tests
- ✅ Roundtrip: Markdown → AST → JSON → AST preserves semantics

---

### Week 3: The Core Hypothesis Test

**Goal:** Does the two-step flow produce better code than direct generation?

**Method:**
1. Select 20 HumanEval problems (varied difficulty)
2. Test both approaches with 3 LLMs (Claude, GPT-4, Gemini)

**Approach A (Baseline): Direct Code Generation**
```
Problem → LLM → Python code
```

**Approach B (Treatment): Spec-First Generation**
```
Problem → LLM → .llang spec → LLM → Python code
```

**Metrics:**

| Metric | Target | Measurement |
|--------|--------|-------------|
| **Code correctness** | +30% | % of test cases passing |
| **Bug density** | -30% | Bugs found in manual review |
| **Type safety** | +40% | Correct type annotations |
| **Test coverage** | +50% | Edge cases handled |
| **Spec quality** | >80% | % valid specs generated |

**Critical Questions:**
- Does the structured thinking actually improve final code?
- Is the two-step process worth the overhead?
- Which LLMs benefit most from specs?
- What types of problems benefit most?

**This is the validation that matters.** If code quality doesn't improve, the project fails.

---

### Week 4: Decision Point

**Three outcomes:**

#### ✅ Strong Validation (Go)
- Specs are 20%+ faster to review
- LLM correctness improves 30%+
- Transpiled code is maintainable
- **Action:** Proceed to Phase 2 (more languages, tooling)

#### ⚠️ Partial Validation (Iterate)
- Some benefits but not across the board
- **Action:** Focused iteration on weak areas, 2 more weeks

#### ❌ Hypothesis Rejected (Pivot/Stop)
- No measurable benefits
- **Action:** Document learnings, pivot or abandon

---

## Critical Design Decisions (Locked)

| Decision | Rationale | Status |
|----------|-----------|--------|
| **Markdown-adjacent primary syntax** | Natural for humans and LLMs, avoids Sapir-Whorf effects | ✅ Locked |
| **No `:implementation` field** | Preserves language-agnostic value proposition | ✅ Locked |
| **Structured Expr AST** | Required for reliable transpilation | ✅ Locked |
| **Structured Effect objects** | Enables policy checking and mocking | ✅ Locked |
| **Example metadata** | Required for test generation | ✅ Locked |
| **Minimal type system** | Reduce complexity, iterate based on needs | ✅ Locked |
| **Phase 0 validation first** | Validate with humans before scaling | ✅ Locked |

---

## Open Questions (To Resolve in Week 1)

### 1. Precondition Compilation
- Default to assertions in dev mode?
- Configurable via CLI flag?

### 2. Naming Conventions
- Canonical snake_case in specs?
- Transpiler adapts to target language?

### 3. Error Handling
- Result types everywhere?
- Or allow idiomatic exceptions per language?

---

## Success Metrics (4-Week Checkpoint)

**Quantitative (The Numbers That Matter):**
- ✅ Spec-first code has 30%+ better test pass rate than direct generation
- ✅ Spec-first code has 30%+ fewer bugs in manual review
- ✅ 20+ LLM-generated specs with >80% parse success
- ✅ 10 hand-written specs successfully transpile and generate passing tests

**Qualitative:**
- ✅ Specs genuinely force clearer thinking (not just busywork)
- ✅ LLMs generate valid specs in 1-2 iterations
- ✅ Final implementations are more correct than baseline
- ✅ Clear use cases where specs add the most value identified

---

## Immediate Next Steps

**This week:**
1. ✅ Finalize `SPEC.md` (this document)
2. ⬜ Create project structure
3. ⬜ Implement AST dataclasses
4. ⬜ Write markdown parser (basic)
5. ⬜ Hand-write 10 example specs

**Next week:**
- Recruit Phase 0 participants
- Run human validation experiments
- Iterate on syntax based on feedback

---

## Appendix: Comparison of Syntaxes

### Markdown-Adjacent (Primary)
```claude-lang
function add(a: Integer, b: Integer) -> Integer
requires: a > 0 and b > 0
```

**Pros:** Natural, readable, flexible  
**Cons:** Requires custom parser

### JSON (Machine Interchange)
```json
{
  "name": "add",
  "input_schema": {
    "fields": {
      "a": {"name": "Integer"},
      "b": {"name": "Integer"}
    }
  }
}
```

**Pros:** Standard, easy tooling  
**Cons:** Extremely verbose

### S-Expression (Optional)
```lisp
(function add
  (input (a Integer) (b Integer))
  (output Integer)
  (requires (and (> a 0) (> b 0))))
```

**Pros:** Homoiconic, minimal syntax  
**Cons:** Unfamiliar to most developers

**Decision:** Markdown-adjacent for authoring, JSON for APIs, S-expr optional.

---

## Document Status

**Version:** 0.1.0  
**Status:** Implementation Ready  
**Supersedes:** PROPOSAL.claude.md, PROPOSAL.gemini.md, PROPOSAL.gpt.md  
**Next Review:** After Week 1 validation results

---

*This specification is the canonical reference for Lambda Lang v0.1 implementation.*

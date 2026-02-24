# λ-Lang (Lambda Lang)

**A language-agnostic specification format for function contracts, designed collaboratively by multiple AI models.**

```
Natural Language → λ-Lang Spec → Code
```

Instead of asking LLMs to generate code directly, you ask them to produce a *verified specification first* — explicit inputs, outputs, side effects, preconditions, and examples — then generate code from that spec. The spec is the thinking step.

---

## The Problem

When you ask an LLM to write a function, it generates code. That code may be mostly right. But "mostly right" is where bugs live:

- Edge cases silently dropped
- Side effects undeclared (does this hit the DB? an API? both?)
- Error handling vague or missing
- Hard to review without reading the implementation

## The Hypothesis

`Problem → Spec → Code` produces better results than `Problem → Code`.

A λ-Lang spec forces the LLM to *articulate* the contract before implementing it:

```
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
```

Human reviews the spec — not the code. Then the spec transpiles to Python, TypeScript, Kotlin, Rust.

## Early Results

We've run two experiments comparing direct generation vs. spec-first generation:

| Problem | Baseline | Spec-First | Delta |
|---------|----------|------------|-------|
| Compound interest | 5/6 tests (83%) | 6/6 tests (100%) | +17% |
| Payment processor | Correct, 52 tests | Correct, 23 focused tests | Better quality |

Experiment 1: spec-first caught a `years = 0` edge case the baseline missed entirely.

Experiment 2: both implementations correct, but spec-first produced superior architecture (functional vs. OOP), requirement-driven tests, and explicit traceability to contracts.

Full analysis: [`experiments/analysis.md`](experiments/analysis.md)

---

## Multi-Model Collaboration

λ-Lang was designed collaboratively by Claude, GPT, and Gemini — each proposing syntax and semantics, critiquing each other's ideas, and synthesizing a final design. The proposals are preserved:

| Model | Proposal | Notes |
|-------|----------|-------|
| [Claude](archive/PROPOSAL.claude.md) | Hybrid synthesis, structured Expr AST, Phase 0 human validation | Final synthesizer |
| [GPT](archive/PROPOSAL.gpt.md) | Structured AST nodes, example metadata, JSON-first interchange | Core AST contributor |
| [Gemini](archive/PROPOSAL.gemini.md) | Minimalist discipline, S-expression syntax, scope control | Anti-creep watchdog |

Each model also wrote a comparison of the others: [`archive/`](archive/)

The synthesized consensus became [`SPEC.md`](SPEC.md).

---

## What's Here

```
llang/
├── SPEC.md                    # The canonical specification
├── STATEMACHINES.md           # State machine spec (v0.2 draft)
├── archive/                   # Raw proposals from each model
│   ├── PROPOSAL.claude.md
│   ├── PROPOSAL.gemini.md
│   ├── PROPOSAL.gpt.md
│   └── COMPARE.*.md           # Cross-model critiques
├── src/llang/
│   ├── ast/nodes.py           # Canonical AST dataclasses
│   └── parser/markdown.py     # Markdown → AST parser (working)
├── tests/                     # Test suite (passing)
├── experiments/
│   ├── analysis.md            # Experiment results
│   ├── baseline/              # Direct generation implementations
│   └── spec_first/            # Spec-first implementations + specs
└── examples/
    └── charge_card.llang      # Example specification
```

## Getting Started

```bash
# Set up environment
uv sync

# Run tests
uv run pytest
```

Parse a spec:

```python
from llang.parser.markdown import MarkdownParser

parser = MarkdownParser()
spec = parser.parse_file("examples/charge_card.llang")

print(spec.name)                    # "charge_credit_card"
print(spec.output_schema.name)      # "Result"
print(len(spec.examples))           # 2
```

---

## Status

**Pre-alpha.** The spec format is stable. The markdown parser works. The transpiler (spec → code scaffold) is next.

The core hypothesis is validating. We're running more experiments.

---

## License

MIT

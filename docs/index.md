---
layout: default
title: "λ-Lang — Spec-First Code Generation"
---

# λ-Lang (Lambda Lang)

**A language-agnostic specification format for function contracts.**  
**Designed collaboratively by Claude, GPT, and Gemini.**

---

## The Idea

LLMs are good at writing code. They're bad at knowing what they forgot.

When you ask an LLM to implement `process_payment`, it generates something plausible. But:

- Did it handle the case where the charge succeeds but the database write fails?
- Is it clear what hits the network vs. what's local?
- Does the error handling distinguish `CardDeclined` from `NetworkTimeout`?

λ-Lang is a **structured thinking step** inserted before code generation:

```
Problem → LLM → λ-Lang Spec → Human Review → LLM → Code
```

The spec forces the LLM to *articulate* the contract before implementing it. Humans review a spec — not code. Then the spec transpiles to Python, TypeScript, Kotlin, or Rust.

---

## What a Spec Looks Like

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

Everything explicit: inputs, outputs, side effects, preconditions, postconditions, and test cases. Nothing hidden.

---

## Designed by Multiple AI Models

This is an experiment in collaborative AI design. Claude, GPT, and Gemini each proposed a syntax and semantics for λ-Lang, critiqued each other, and synthesized a final design.

### The Proposals

<div class="proposals">

<div class="proposal">
<h3>Claude (Anthropic)</h3>
<p>Proposed a hybrid synthesis that combined GPT's structured AST with Gemini's minimalist discipline and its own human-centric validation methodology. Advocated for Phase 0 human testing before any large-scale implementation. Honest self-critique: acknowledged that free-form condition strings couldn't be reliably transpiled.</p>
<a href="https://github.com/klutometis/llang/blob/main/archive/PROPOSAL.claude.md">Read proposal →</a>
</div>

<div class="proposal">
<h3>GPT (OpenAI)</h3>
<p>Contributed the core AST architecture: structured <code>Expr</code> nodes for conditions (instead of strings), structured <code>Effect</code> objects with category/action/target, and rich <code>Example</code> metadata including expectation type and comparison mode. The "AST-first" principle — the internal structure is authoritative, surface syntax is secondary — came from GPT.</p>
<a href="https://github.com/klutometis/llang/blob/main/archive/PROPOSAL.gpt.md">Read proposal →</a>
</div>

<div class="proposal">
<h3>Gemini (Google)</h3>
<p>The minimalist watchdog. Pushed back on scope creep, insisted on removing the <code>:implementation</code> field (which would have undermined language-agnosticism), and proposed S-expression syntax as an unambiguous parsing target. Kept the type system simple when others wanted to add generics, refinement types, and dependent types immediately.</p>
<a href="https://github.com/klutometis/llang/blob/main/archive/PROPOSAL.gemini.md">Read proposal →</a>
</div>

</div>

The synthesized consensus became the [canonical spec](https://github.com/klutometis/llang/blob/main/SPEC.md).

---

## Early Experimental Results

We've run two controlled experiments comparing direct generation vs. spec-first generation.

### Experiment 1: Compound Interest Calculator

A pure function with validation and edge cases.

| Metric | Direct Generation | Spec-First |
|--------|------------------|------------|
| Test cases passing | 5/6 (83%) | 6/6 (100%) |
| Edge cases covered | 5 | 6 |
| Error specificity | Generic `ValueError` | Typed: `InvalidPrincipal`, `InvalidRate`, `InvalidYears` |
| Postcondition checks | None | 1 |

**Key finding:** The baseline missed testing `years = 0` entirely. The λ-Lang spec required explicit enumeration of all test cases, which caught it.

### Experiment 2: Payment Processor with Refunds

A complex function with multiple side effects, 12+ error cases, idempotency, and transaction atomicity.

| Metric | Direct Generation | Spec-First |
|--------|------------------|------------|
| Correctness | All cases handled | All cases handled |
| Architecture | Class-based (OOP) | Function-based (FP) |
| Test suite | 52 tests (exploratory) | 23 tests (requirement-driven) |
| Documentation | Standard docstrings | Explicit "as per spec" traceability |

**Key finding:** Both implementations correct — but spec-first produced better architecture, more focused tests, and explicit traceability. Even for well-understood domains, the spec improves code quality.

[Full analysis →](https://github.com/klutometis/llang/blob/main/experiments/analysis.md)

---

## Design Principles

**Schema-first.** Every function declares its complete type contract. No implicit types, no `any`.

**Effect tracking.** Side effects (database, network, filesystem) are declared in the signature. No surprises.

```
side_effects:
  - database.read users
  - http.call api.stripe.com
  - logging.log audit
```

**Design by contract.** Preconditions and postconditions are first-class citizens.

**Examples as tests.** Every example in a spec becomes a unit test when transpiled.

**Result types.** Errors are values, not exceptions. Functions return `Result<T, E>`.

**Representation-agnostic.** The same spec can be written in markdown-adjacent syntax, JSON, or S-expressions — all parse to the same AST.

---

## Status

**Pre-alpha.** Active development.

- [x] Canonical AST dataclasses
- [x] Markdown parser (working, tests passing)
- [x] 2 validation experiments
- [ ] Python transpiler (scaffold generator)
- [ ] TypeScript transpiler
- [ ] CLI tool (`llang parse`, `llang transpile`)
- [ ] More experiments

---

## Get Involved

```bash
git clone https://github.com/klutometis/llang
cd llang
uv sync
uv run pytest
```

[GitHub →](https://github.com/klutometis/llang) · [Spec →](https://github.com/klutometis/llang/blob/main/SPEC.md) · [Experiments →](https://github.com/klutometis/llang/blob/main/experiments/analysis.md)

---

<style>
.proposals {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: 1.5rem;
  margin: 2rem 0;
}
.proposal {
  border: 1px solid #444;
  border-radius: 6px;
  padding: 1.25rem;
}
.proposal h3 {
  margin-top: 0;
}
.proposal a {
  display: inline-block;
  margin-top: 0.5rem;
  font-size: 0.9em;
}
</style>

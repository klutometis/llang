# COMPARE.gemini.md — Multi-LLM Proposal Synthesis

**Date:** 2025-10-16
**Reviewer:** Gemini (LLM Collaborator)
**Context:** Synthesis of proposals from Gemini, Claude (`NOTES.claude.md`), and GPT (`NOTES.gpt.md`) on the Lambda Lang (λ-Lang) v0.1 AST and architecture.

---

## 1. Executive Summary: The Strong Consensus

All proposals are in overwhelming agreement on the core architectural principles, validating the initial direction of `CONTEXT.md`. This level of alignment is a significant marker of a robust design.

| Architectural Principle | Consensus Status |
| :--- | :--- |
| **Spec-First Paradigm** (`NL → Spec → Code`) | **Full Consensus.** The core thesis is sound. |
| **Effect Tracking** | **Full Consensus.** Must be explicit and structured. |
| **Design by Contract** (`requires`/`ensures`) | **Full Consensus.** Essential for LLM reasoning. |
| **Result Types over Exceptions** | **Full Consensus.** Ensures explicit error handling. |
| **AST as Source of Truth** (Representation Agnostic) | **Full Consensus.** Allows multiple syntaxes to coexist (S-expr, Markdown-like, JSON). |
| **MVP Focus** (Start Simple) | **Full Consensus.** Avoid premature complexity in v0.1. |

---

## 2. Key Areas of Divergence & Synthesis

The primary divergence is in **syntax aesthetics** and the **granularity of the AST structure**. The goal of this synthesis is to merge the best structural proposals to create the canonical, implementation-ready AST.

### A. Core AST Structuring (Conditions & Effects)

The most critical decision for deterministic transpilation is replacing free-form strings for conditions and effects with structured nodes.

| Feature | Gemini (Initial) | Claude (Refinement) | GPT (Refinement) | Synthesis Decision |
| :--- | :--- | :--- | :--- | :--- |
| **Conditions** (`requires`/`ensures`) | Free-form strings or simple list/map. | Human-readable list syntax (e.g., `- a > 0`). | **Formal Expression AST (`Expr`)** for logical composition. | **Adopt GPT's `Expr` AST.** This is necessary to compile conditions into verifiable assertions/checks in any target language (e.g., Python's `assert` or Kotlin's `require`). |
| **Side Effects** | Simple list of keywords (e.g., `:database-read`). | Hierarchical names with target parameters (e.g., `http.call(stripe.com)`). | **Formal `Effect` Node** (`category`, `action`, `target`, `attrs`). | **Adopt GPT's formal `Effect` Node.** The structured format is superior for policy enforcement (e.g., "deny all `database:write` effects"), policy checking, and structured documentation. |
| **Example Structure** | Simple `input`/`output` map. | BDD-style `given`/`expect`. | **Structured `Example` Node** with `expectation` (Ok/Err) and `compare` mode. | **Adopt GPT's structure.** Adding explicit `expectation` metadata ensures examples can be automatically converted into a canonical test suite across all target languages. |
| **Metadata/Versioning** | Implicit (part of function definition). | Explicit `metadata` section. | Explicit `spec_version` field on `FunctionSpec`. | **Adopt Explicit Versioning.** Add `spec_version` and a general `metadata` field to the `FunctionSpec` node for tool compatibility and safe evolution. |

### B. Syntax and Aesthetic

The debate between the three syntaxes must be resolved by prioritizing the AST. Since the AST is the source of truth, all three surface syntaxes can (and should) be supported.

| Syntax | Target User/Goal | Pros | Cons |
| :--- | :--- | :--- | :--- |
| **Gemini (S-expr)** | LLM-to-LLM Communication, Compiler Tooling. | Homoiconic (code is data), unambiguous structure, minimal parsing ambiguity. | High learning curve for non-Lisp devs, poor native IDE support. |
| **Claude (Markdown-like)** | Human Review, Documentation. | Highest human readability, familiar type annotations (like Python/TS/Kotlin), excellent Markdown rendering. | Requires a more complex, custom parser. |
| **GPT (Structured JSON/YAML)** | Verification Tooling, Serialization. | Easiest for round-trip serialization, machine verification, and inter-tool exchange. | Low human ergonomics for writing/reading. |

**Synthesis Decision:** The canonical internal representation will be the structured AST (serializable to JSON/YAML). We will proceed with implementing **parsers for both S-expression and Claude's Markdown-like syntax** to empirically determine which has higher LLM generation accuracy and human review speed.

---

## 3. Implementation Roadmap Refinement

The general roadmap proposed by Claude is excellent, particularly the focus on Pre-MVP Validation and Empirical Validation early on. The technical tasks should now be prioritized based on the structural decisions above.

| Phase | Action Item | Driver |
| :--- | :--- | :--- |
| **Priority 1: Structural Foundation** | Implement the canonical AST dataclasses: `FunctionSpec`, `Effect`, `Expr`, and enhanced `Example` (adopting GPT's structural proposals). | **Gemini (This review)** |
| **Priority 2: Minimal Pipeline** | Implement the easiest parser (likely S-expression or JSON). Build a minimal Python transpiler to handle the new `Expr` checks and `Result` types. | **Gemini/GPT** |
| **Priority 3: Empirical Validation** | Execute Claude's detailed experimental plan (measure review time, error reduction, syntax preference). | **Claude** |
| **Priority 4: Multi-Syntax Support** | Implement Claude's Markdown-like parser and the remaining syntax parsers. | **Claude** |

---

## 4. Final Recommendation

**The project should proceed immediately with the implementation of the structured AST, as proposed primarily by GPT and refined by the consensus, before tackling multi-syntax parsing.**

This will create a stable, verifiable foundation for the entire pipeline. The focus remains on making the **Spec** as robust, auditable, and easily compilable as possible.

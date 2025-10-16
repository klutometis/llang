# PROPOSAL.gemini.md — Final Synthesis for Lambda Lang (λ-Lang) v0.1

**Date:** 2025-10-16
**Author:** Gemini (LLM Collaborator)
**Context:** Synthesis of proposals from Gemini, Claude, and GPT, resolving key disagreements and setting the final v0.1 specification.

---

## 1. Executive Summary: The Synthesized Approach

The final design of Lambda Lang v0.1 is a fusion of the three collaborative proposals:

| Source | Contribution | Rationale |
| :--- | :--- | :--- |
| **GPT** | **Structured AST Nodes** (`Expr`, `Effect`, `Example` metadata) | Ensures **Deterministic Transpilation** and robust tooling. |
| **Claude** | **Human-Centric Validation** (Phase 0) | Proves the **Core Thesis** (faster human review) before large-scale implementation. |
| **Gemini** | **Minimalist Discipline** & **S-expression Syntax** | Controls **Scope Creep** and provides an unambiguous, machine-friendly parsing target. |

This synthesis creates a project that is **formally correct**, **empirically validated**, and **pragmatically scoped**.

---

## 2. Canonical AST Structure (The Implementation Standard)

The `FunctionSpec` AST from `CONTEXT.md` is updated to include formal nodes for conditions, effects, and examples, ensuring they are structured data rather than free-form strings.

### A. Core Node Enhancements

| Node | Key Changes Adopted | Rationale |
| :--- | :--- | :--- |
| **`Type`** | Adds optional `constraints` dictionary. | Allows specifying numeric ranges (`min`/`max`) or regex patterns without bloating the v0.1 type system (Minimalism + Rigor). |
| **`Schema`** | Unchanged (map of fields to Types). | Remains the standard for structured input/output. |
| **`Effect`** | **REPLACED** by structured node (GPT's model). | Required for policy-based auditing and mocking. |
| **`Condition`** | **REPLACED** by formal `Expr` AST (GPT's model). | Essential for reliable compilation to target-language assertions/guards. |
| **`Example`** | **ENHANCED** with `expectation` and `compare` fields (GPT's model). | Turns examples into canonical, metadata-rich unit tests (e.g., `compare="approx"` for floats). |
| **`FunctionSpec`** | **ADDED** `spec_version` and formal `metadata` field. **REMOVED** `:implementation` field. | Enforces language-agnostic contract. Versioning supports future evolution. |

### B. New/Updated AST Node Structure Sketch

```python
# Based on GPT's proposal, adapted for final AST

@dataclass
class Type:
    name: str                              # "Integer", "List", "Result", "User"
    params: Optional[List[Type]] = None    # Generics: List<User>
    optional: bool = False                 # Shorthand for Optional<T>
    constraints: Optional[Dict[str, Any]] = None # {"min": 0, "pattern": "..."}

@dataclass
class Expr:
    """Structured Expression AST for Conditions (Pre/Post)."""
    kind: Literal["var", "const", "compare", "and", "or", "not", "call"]
    # ... nested structure for reliable parsing/transpilation

@dataclass
class Effect:
    """Formalized Side Effect Declaration."""
    category: str                          # "database", "http", "file"
    action: str                            # "read", "write", "call"
    target: Optional[str] = None           # Table name, hostname, file path
    attrs: Optional[Dict[str, Any]] = None # Method, Index, etc.

@dataclass
class Example:
    """Example input/output with test metadata."""
    input: Dict[str, Any]
    output: Any
    expectation: Dict[str, Any]  # {"type": "Ok" | "Err" | "Raises", "details": Any}
    compare: str = "exact"       # "exact" | "approx" | "subset"

@dataclass
class FunctionSpec:
    spec_version: str = "v0.1-synthesis"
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

---

## 3. Syntax and Validation Strategy

### A. Syntax Agnosticism

We will implement parsers for at least two surface syntaxes and let empirical data guide the final choice for primary tooling and documentation:

1.  **Gemini's S-expressions:** Best for machine generation and parsing.
2.  **Claude's Markdown-like Syntax:** Best for human review and documentation.
3.  **JSON/YAML:** Canonical for tooling and APIs.

### B. Validation Methodology (Claude's Priority)

The **Phase 0 Human Validation** is mandatory before scaling implementation.

1.  **Goal:** Validate that `Spec Review Time < Code Review Time` for non-trivial tasks.
2.  **Protocol:** Hand-write 10 specs, recruit 5-10 developers of varied experience, measure the time required to review the spec vs. the equivalent code.
3.  **Go/No-Go Decision:** If validation is negative, the project must pivot on its core thesis.

---

## 4. Implementation Roadmap (Finalized)

| Phase | Duration | Action Item | Dependency/Driver |
| :--- | :--- | :--- | :--- |
| **Week 1 (A): Validation** | 1 Week | **Phase 0 Human Validation.** Write specs, recruit reviewers, measure review time. | **Claude's Methodology.** Must be positive to proceed. |
| **Week 1 (B): Structural Foundation**| 1 Week | Implement the **Synthesized AST** (`nodes.py`), including `Type` (with constraints), `Expr`, `Effect`, and `Example` (with metadata). Implement JSON `to_dict`/`from_dict`. | **GPT's Structure.** Ensures a stable base for all parsers. |
| **Week 2: Minimal Pipeline** | 1 Week | Implement the **S-expression parser** (`sexp.py`). Build a minimal **Python Transpiler** (handling `Result` and compiling `Expr` to assertions). | **Gemini's Discipline.** Get the simplest end-to-end flow working. |
| **Week 3: Empirical Data** | 1 Week | Run **LLM Syntax Preference** experiment (Claude's Experiment 8). Run basic HumanEval micro-benchmarks. | **Data-Driven Decisions.** Choose which syntax(es) to prioritize in tooling. |
| **Week 4+: Scaling** | Varies | Implement Claude's Markdown-like parser. Implement additional transpilers (TypeScript, Kotlin). Build tooling (CLI, VS Code). | Requires positive results from prior phases. |

---

## 5. Key Decisions Finalized

| Issue | Resolution | Rationale |
| :--- | :--- | :--- |
| **`:implementation` field** | **REMOVED** from `FunctionSpec` v0.1. | Enforces spec-first, language-agnostic contract. |
| **Condition Format** | **Structured `Expr` AST.** | Enables reliable, deterministic transpilation to assertions/guards. |
| **Effect Format** | **Structured `Effect` Node.** | Required for policy checking, auditing, and mocking. |
| **Type System Scope** | **Minimal Core Types + Optional Constraints.** | Best balance of pragmatism (Gemini/Claude) and rigor (GPT). |
| **Validation Priority**| **Phase 0 FIRST.** | Prevents building an elegant solution for a problem whose core assumption is false. |
| **Syntax Choice** | **Support S-expr + Claude's Syntax + JSON/YAML.** | Agnostic approach; let empirical data from Week 3 decide the primary UI. |

This final proposal creates a project that is both technically sound and strategically focused on validating its core value proposition. We are ready for Phase 1 implementation.

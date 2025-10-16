# COMPARE.gpt.md — Comparison of GPT, Claude, and Gemini proposals

Date: 2025-10-16

Purpose
-------
Concise, actionable comparison between:
- "GPT" — my (assistant) proposal (earlier review / recommendations),
- "Gemini" — the Gemini review (attached),
- "Claude" — the Claude review (attached).

This note highlights agreements, key differences, a recommended synthesis for v0.1, a minimal AST sketch, prioritized next steps, and open questions.

Short summary
-------------
- Strong agreement across all three reviewers on the core thesis: spec-first (contract/spec → human review → transpile → code) is valuable.
- Main tensions: surface syntax (S-expr vs markdown-like), whether to keep an :implementation field, and how expressive the type/condition systems should be for v0.1.
- Recommended synthesis: one canonical internal AST (small and explicit), remove :implementation for v0.1, use a tiny Expr AST for pre/postconditions, keep the type system minimal, and support multiple surface serializations (JSON canonical + S-expr parser + readable markdown serializer).

Where we agree (high-confidence)
-------------------------------
- Spec-first pipeline is the right approach.
- Make side-effects explicit and reviewable.
- Use examples as canonical tests (documentation + test generation + few-shot).
- Prefer explicit Result<T, E> semantics over hidden exceptions.
- Maintain one canonical AST and allow multiple surface syntaxes (isomorphism).

Where we differ (and why it matters)
-----------------------------------
1. Implementation field
   - Gemini: strongly recommends removing `:implementation`.
   - Claude: says implementation may be optional; prefers contract-only initially.
   - GPT: recommended removing or strictly scoping it if used for pure logic.
   - Why it matters: embedding implementation undermines multi-target guarantees and human-review focus. Decision: remove for v0.1.

2. Surface syntax
   - Gemini: favors S-expr (homoiconic, machine-friendly).
   - Claude: favors a markdown-like, TypeScript/Python-flavored syntax (human-friendly).
   - GPT: representation-agnostic; suggests JSON as canonical interchange, implement S-expr parser for LLM experiments, and a readable serializer for human review.
   - Why it matters: readability vs parser robustness vs LLM generation accuracy. Synthesis: support all (AST canonicalization) but ship JSON + S-expr + a human-facing serializer.

3. Type system complexity
   - Gemini & Claude: advise keeping the type system minimal for v0.1.
   - GPT: urges clarity about generics/optionals/result types but agrees to start minimal.
   - Why it matters: a large type system increases transpiler complexity and slows validation. Recommendation: minimal core types for v0.1, extensible metadata for constraints.

4. Preconditions / Condition encoding
   - GPT: strongly recommends replacing free-form condition strings with a small Expr AST.
   - Claude: uses `requires` / `ensures` in examples (didn't mandate AST vs string).
   - Gemini: S-expr examples imply structured conditions.
   - Why it matters: structured conditions enable reliable transpilation into asserts/guards and static checks.

5. Effect representation
   - GPT: recommends structured Effect objects (category/action/target/attrs).
   - Claude: prefers dot-notation readability (database.read).
   - Gemini: suggests hierarchical naming for later versions.
   - Why it matters: structure enables policy checks, mocks, and safer transpilation.

Synthesis recommendation for v0.1
--------------------------------
- Canonical internal AST (source of truth).
- Remove `:implementation` from FunctionSpec for v0.1.
- Condition expressions must be a tiny Expr AST (not raw text).
- Keep type system minimal:
  - Primitives: Integer, Float, String, Boolean
  - Containers: List<T>, Map<K,V>, Optional<T>
  - Product/Record types and Result<T,E>
- Effects: structured objects { category, action, target?, attrs? } with an option to render as dot-notation.
- Serialization strategy:
  - JSON as canonical interchange format (easy parsing/roundtrip).
  - Add an S-expr parser/serializer for LLM workflows (Gemini experiments).
  - Provide a human-facing markdown-like serializer (Claude-style) for review.
- Examples: include expectation metadata (Ok/Err/Raises) and compare mode (exact/approx/subset) for reliable test generation.
- Transpiler contracts:
  - Provide small target runtimes (Result class, helpers).
  - Compile Expr AST to assertions or explicit Err returns (configurable).
  - Generate unit tests from examples (pytest first).

Minimal AST sketch (v0.1)
-------------------------
This is a concise sketch to guide implementation; not exhaustive.

- FunctionSpec
  - name: str
  - spec_version: str
  - input_schema: Schema
  - output_schema: Type
  - preconditions: List[Expr]
  - postconditions: List[Expr]
  - effects: List[Effect]
  - examples: List[Example]
  - metadata: Dict[str, Any]

- Type
  - name: str  # "Integer","List","User"
  - params: Optional[List[Type]]  # generics
  - optional: bool = False
  - constraints: Optional[Dict[str,Any]]

- Expr (tiny AST)
  - kinds: "var", "const", "compare", "and", "or", "not", "call"
  - nodes are nested dictionaries/objects (easy to serialize to JSON or S-expr)

- Effect
  - category: str  # "database","http","file","crypto"
  - action: str    # "read","write","call"
  - target?: str
  - attrs?: Dict[str,Any]

- Example
  - input: Dict[str,Any]
  - output: Any
  - expectation: {"type":"Ok"|"Err"|"Raises","details":Any}
  - compare: "exact"|"approx"|"subset"

Prioritized next steps (implementation-ready)
--------------------------------------------
1. Implement canonical AST dataclasses (nodes.py) including Expr AST, Effect, Example, plus to_dict/from_dict.
2. Remove / ignore `:implementation` in parsers and FunctionSpec validation for v0.1.
3. Implement JSON parser/serializer and roundtrip tests.
4. Implement S-expression parser (small LISP grammar) for LLM experiments.
5. Implement a first-pass Python transpiler:
   - Emit functions with type hints
   - Compile Expr AST to precondition checks (asserts or Err returns)
   - Include a tiny Result runtime and generate pytest tests from examples
6. Run micro-benchmarks (5–20 HumanEval tasks), measure iterations & review time vs direct generation.

Open questions & tradeoffs to settle soon
---------------------------------------
- Expression language: JSON-Expr AST vs JSONLogic vs s-expression DSL. Recommendation: start with tiny LISP-like Expr AST (easy to parse/serialize and translate).
- Preconditions behavior: compile to asserts (dev) vs Err returns (prod). Make transpiler-configurable.
- Error semantics: enforce Result<T,E> for consistency but allow idiomatic mapping per target (via runtime libs).
- Naming/casing across targets: canonical snake_case in AST + per-target transforms.
- How strict to be about inferred vs explicit types (start explicit; add inference later).

Suggested experiments (quick)
---------------------------
- Phase 0: Hand-write 5 specs, run human review sessions (junior/mid/senior) to validate review speed.
- Phase 1: JSON parser + Python transpiler + 10 example specs, ensure roundtrip and tests run.
- Micro-benchmark: compare spec-first vs direct generation on 5–20 tasks; measure iterations, pass rates, and human review time.
- Syntax preference test: ask multiple LLMs to produce specs in S-expr vs Claude-style markdown vs JSON; measure parseability, completeness, and correctness.

Conclusion & offer
-----------------
- All three reviewers provide strong, complementary guidance.
- For rapid validation, follow the synthesis above: small canonical AST, no implementation field, structured Expr & Effects, JSON canonical + S-expr for LLMs + readable serializer for humans.
- I can produce the next concrete artifacts: `src/llang/ast/nodes.py` (dataclasses + serializers) and/or an S-expr parser. Reply with "Please add nodes.py" or "Please add parser" and I'll produce SEARCH/REPLACE blocks for those files.

# PROPOSAL.gpt.md — Lambda Lang (λ-Lang) v0.1 Final Proposal

Date: 2025-10-16

Purpose
-------
This document records the final, synthesized proposal for Lambda Lang v0.1 (λ-Lang)
based on critiques and syntheses from GPT, Claude, and Gemini. It presents the top-level
decisions, canonical AST sketch, rationale, implementation roadmap, validation plan,
and practical next steps for a minimally scoped, testable release.

Executive summary (top-level decisions)
--------------------------------------
- v0.1 will ship a single canonical internal AST (the source of truth). No `:implementation` field in `FunctionSpec`.
- Preconditions and postconditions MUST be structured using a small Expr AST (not free-form strings).
- Effects are structured objects with {category, action, target?, attrs?}.
- Examples are canonical tests: include explicit `expectation` metadata and `compare` mode to enable test generation.
- Start with a minimal type system (primitives, List/Map, Optional, Record, Result<T,E>) and allow optional constraints metadata.
- Implementation scope for v0.1:
  - `nodes.py` — AST dataclasses + to_dict/from_dict
  - JSON parser/serializer (canonical interchange)
  - S-expression parser (for LLM experiments)
  - First-pass Python transpiler (precondition checks, small Result runtime, pytest test generator)
- Validate the core thesis with Phase 0 human experiments (hand-written specs + human review) and a small micro-benchmark on HumanEval tasks.

Guiding principles
------------------
- AST-first: the internal AST is authoritative; surface syntaxes are serializers/deserializers.
- Keep v0.1 minimal but extensible (optional constraints metadata allowed).
- Structured expressions and effects enable deterministic transpilation, policy checks, and test generation.
- Validate with humans early (Phase 0) before expanding complexity.

Canonical AST (concise sketch for v0.1)
---------------------------------------
This is the canonical shape we will implement in `src/llang/ast/nodes.py`.

- Type
  - name: str  # e.g. "Integer", "Float", "String", "Boolean", "List", "Result", "User"
  - params: Optional[List[Type]]  # generics: List<User>
  - optional: bool = False
  - constraints: Optional[Dict[str, Any]]  # {"min":0, "pattern":"^tok_"}
- Schema
  - fields: Dict[str, Type]
  - required: Optional[List[str]]
- Expr (tiny expression AST)
  - kind: "var" | "const" | "compare" | "and" | "or" | "not" | "call" | "in" | "len"
  - fields depend on kind (e.g., compare: {op,left,right}; call: {func,args})
  - serializable to JSON and S-expr
- Effect
  - category: str  # "database","http","file","crypto"
  - action: str    # "read","write","call"
  - target?: Optional[str]
  - attrs?: Optional[Dict[str,Any]]
- Example
  - input: Dict[str,Any]
  - output: Any
  - expectation: {"type":"Ok"|"Err"|"Raises", "details"?:Any}
  - compare: "exact"|"approx"|"subset"
  - metadata: Optional[Dict[str,Any]]
- FunctionSpec
  - spec_version: str
  - name: str
  - input_schema: Schema
  - output_schema: Type
  - preconditions: List[Expr]
  - postconditions: List[Expr]
  - effects: List[Effect]
  - examples: List[Example]
  - metadata: Dict[str,Any]

Rationale highlights
--------------------
- Remove `:implementation` for v0.1: embedding implementation undermines multi-target guarantees and the contract-first workflow. If a pure-logic DSL is desired later, add it as a clearly scoped, optional extension.
- Expr AST: structured expressions are necessary to compile pre/postconditions reliably across targets and to enable static checking.
- Structured Effects: enable policy enforcement (e.g., deny outbound http), effect mocking in generated tests, and clearer human review.
- Examples-as-tests: making examples explicit tests closes the feedback loop (spec → transpile → test) and yields measurable signals for improvement.

Expr AST: design & examples
--------------------------
Nodes should be small and composable so they are easy to parse and translate.

- Compare example: `amount > 0`
```json
{ "kind":"compare", "op":">", "left": {"kind":"var","name":"amount"}, "right":{"kind":"const","value":0} }
```

- Regex match: `matches(card_token, "^tok_")`
```json
{ "kind":"call", "func":"matches", "args":[ {"kind":"var","name":"card_token"}, {"kind":"const","value":"^tok_"} ] }
```

- Logical composition:
```json
{ "kind":"and", "args":[ expr1, expr2 ] }
```

Benefits:
- Deterministic compilation to asserts/guards.
- Static validation (e.g., unknown variable names, type mismatches).
- Portable representation across target languages.

Effect model: structure for policy & tests
-----------------------------------------
Example structured effect:
```json
{ "category":"http", "action":"call", "target":"api.stripe.com", "attrs": {"method":"POST"} }
```

Benefits:
- Linting/policy checks can block unwanted effects.
- Test harness can auto-mock declared side effects.
- Human review sees both "what" and "where" effects occur.

Examples-as-tests: canonical test metadata
------------------------------------------
Example fields must enable auto-generation of unit tests.

- expectation: one of { "Ok", "Err", "Raises" } plus optional details.
- compare modes:
  - exact — equality
  - approx — numeric tolerance
  - subset — output must include at least these fields

Generated pytest tests will:
- Construct inputs
- Arrange mocks for declared effects
- Call transpiled function
- Assert expectation per compare mode

Transpiler contracts & runtime mapping
-------------------------------------
- Default Result<T,E> mappings:
  - Python: provide a tiny Result class (Ok/Err) in runtime helpers. Optionally map to exceptions via transpiler flag.
  - TypeScript: discriminated unions ({ok:true,value}|{ok:false,error}).
  - Kotlin: sealed classes or equivalent Result/Either.
- Precondition handling (configurable per transpile):
  - `--preconditions=assert` (development; compile to asserts/require)
  - `--preconditions=return` (production; return Err on violation)
- Expr compilation:
  - `compare`/`and`/`or` → boolean expressions
  - `call("matches", ...)` → regex match in target language
  - `len(...)` → `.length` / `len()` mapping depending on target
- Naming transforms:
  - AST uses canonical snake_case.
  - Per-target casing rules applied at transpilation (snake_case → camelCase for TS/Kotlin if configured).

Validation plan (Phase 0)
-------------------------
Before broad implementation, run a short human validation:

1. Hand-write 10 specs across easy/medium/hard tasks (include some with effects).
2. Recruit 5 reviewers (2 junior, 2 mid, 1 senior).
3. Measure:
   - Time to verify a spec vs time to review a generated implementation.
   - Number and severity of issues found in spec vs code review.
4. Micro-benchmark:
   - Pick 5–20 HumanEval tasks.
   - For each: author spec (manually), transpile to Python, run tests vs baseline direct-code generation.
5. Decision point: continue with broader implementation if spec-first shows improvement in review speed and correctness.

Minimal implementation roadmap (short)
-------------------------------------
- Week 0 (days): Implement canonical AST dataclasses + to_dict/from_dict (`src/llang/ast/nodes.py`).
- Week 1: JSON serializer/parser + roundtrip unit tests.
- Week 2: S-expression parser (small LISP grammar) and tests.
- Week 3: First-pass Python transpiler:
  - Emit typed function signature, docstring with effects/examples.
  - Compile Expr AST to asserts or Err returns (configurable).
  - Include tiny Result runtime and tests generator (pytest).
- Week 4: Run Phase 0 validation and micro-benchmarks; analyze metrics and iterate.
- Post-Phase 0: implement Claude-style human serializer and additional transpilers (TS/Kotlin) if validation positive.

CLI & tooling suggestions
-------------------------
- `llang validate spec.json`         # schema + Expr static checks + lint
- `llang transpile spec.json --target python --preconditions=assert`
- `llang tests spec.json --runner pytest`
- Later: LSP server for inline diagnostics and Expr linting

Open questions & recommended defaults
------------------------------------
Settle these defaults for v0.1 to avoid bikeshedding:
- Expression language: tiny Lisp-like Expr AST (parses easily from S-expr and compiles cleanly).
- Precondition runtime behavior: default `assert` in dev, `return Err` in prod (configurable).
- Error semantics: keep Result<T,E> in spec; allow transpiler flag to map to exceptions per target.
- Type constraints: supported as optional metadata from day 1; not required for all types.

Quick nodes.py skeleton (brief)
------------------------------
`src/llang/ast/nodes.py` should expose dataclasses:
- Type, Schema, Expr (or Expr subclasses), Effect, Example, FunctionSpec
- Implement: `to_dict()`, `from_dict()`, equality, and helpful `__repr__`.
- Keep serialization deterministic to enable roundtrip tests.

Suggested example (human-readable):
```python
@dataclass
class Type:
    name: str
    params: Optional[List['Type']] = None
    optional: bool = False
    constraints: Optional[Dict[str,Any]] = None
```

Next action (what I can produce now)
------------------------------------
I can generate the full `src/llang/ast/nodes.py` implementation next. If you want me to proceed, reply with:
- "Please add nodes.py" — I will produce SEARCH/REPLACE blocks for that file.
- Or "Please add parser" — I will produce S-expression grammar and parser code.

Suggested shell commands after applying these changes
---------------------------------------------------
```bash
git add PROPOSAL.gpt.md
git commit -m "Add PROPOSAL.gpt.md: final Lambda Lang v0.1 design and roadmap"
```

Acknowledgements
----------------
This proposal synthesizes the strengths of:
- GPT: formal AST, Expr and Effect structure, examples-as-tests
- Gemini: minimal scope and S-expr friendliness for LLM-to-LLM workflows
- Claude: human-centric experimental validation and readable surface syntax

The recommended path balances machine-friendliness, human reviewability, and pragmatism to validate the spec‑first hypothesis quickly.

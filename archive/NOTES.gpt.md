# NOTES.gpt.md — GPT review notes for CONTEXT.md

Date: 2025-10-16

Summary
-------
CONTEXT.md is a strong, pragmatic proposal: the "spec-first" thesis is well argued and the architecture (spec → human review → transpile → multi-target) is clear and actionable. The emphasis on explicit contracts, effect tracking, and examples-as-tests is high-leverage for LLM-driven code generation.

This note captures concrete recommendations, minimal AST changes, prioritized next steps, and open questions to help move the project from design to a working prototype.

Key recommendations (short)
---------------------------
- Tighten and formalize the Type system (primitives, containers, Option, Result, unions, named/enum types, constraints).
- Replace free-form condition strings with a small expression AST (not raw strings) so conditions can be compiled into target languages.
- Structure Effect declarations (category/action/target/attrs) rather than using raw strings.
- Treat Examples as canonical tests: add expectation metadata (Ok/Err, comparison mode) so examples can be auto-converted into runnable unit tests.
- Define canonical Result-to-target mappings plus a small runtime lib per target so semantics are consistent across languages.
- Add spec_version and function-level metadata for safe evolution and tool compatibility.

Why these matter (brief)
------------------------
- Types + structured conditions are necessary for deterministic transpilation and automated checks (preconditions → assertions).
- Structured effects enable policy checks, mocking, and clearer human review.
- Examples-as-tests creates a tight feedback loop: spec → transpile → run tests.
- Versioning prevents accidental breakage when specs or transpilers evolve.

Suggested minimal AST edits
---------------------------
(These are recommendations for the canonical AST dataclasses in src/llang/ast/nodes.py)

- Type
  - name: str  # "Integer", "List", "Result", "User"
  - params: Optional[List[Type]] = None  # generics: List<User>
  - optional: bool = False
  - constraints: Optional[Dict[str, Any]] = None  # numeric ranges, regex, etc.

- Schema
  - fields: Dict[str, Type]
  - required: Optional[List[str]] = None

- Effect
  - category: str  # "database", "http", "file", "crypto"
  - action: str    # "read", "write", "call"
  - target: Optional[str] = None  # hostname, resource, table
  - attrs: Optional[Dict[str, Any]] = None

- Expr (small expression AST)  <-- replaces string conditions
  - kinds: Literal["var","const","compare","and","or","not","call"]
  - structure: nested nodes (e.g., {"kind":"compare","op":">","left":Var("page"),"right":Const(0)})

- Condition
  - expr: Expr

- Example
  - input: Dict[str, Any]
  - output: Any
  - expectation: Optional[{"type":"Ok"|"Err"|"Raises","details":Any}]
  - compare: Optional["exact"|"approx"|"subset"]

- FunctionSpec
  - spec_version: str
  - name, input_schema, output_schema, side_effects (List[Effect]), preconditions (List[Condition]), postconditions (List[Condition])
  - examples: List[Example]
  - metadata: Dict[str, Any]

Concrete examples
-----------------
- Condition example (s-expression-like JSON form)
  - { "kind": "compare", "op": ">", "left": {"kind":"var","name":"page"}, "right": {"kind":"const","value":0} }

- Effect example
  - { "category": "database", "action": "read", "target": "users", "attrs": {"index":"user_id"} }

- Example expectation
  - { "input": {"a":2,"b":3}, "output": 5, "expectation": {"type":"Ok"}, "compare": "exact" }

Transpiler & runtime guidance
----------------------------
- Create a small Python runtime (Result class, Ok/Err, helper unwraps) that transpiled code imports when a FunctionSpec uses Result types.
- Define clear translation rules:
  - Result<T,E> → Python: Result class (value object) or Union[T, E] with helper functions. Prefer a Result class for deterministic behavior.
  - Kotlin: sealed classes or Result/Either library.
  - TypeScript: discriminated unions { ok: true, value } | { ok: false, error }.
- Preconditions: compile Expr AST to assertions or explicit Err returns depending on a transpiler flag (dev vs production).
- Examples → tests: generate pytest tests from examples; support approximate comparisons for floats.

Prioritized next steps (implementable)
--------------------------------------
1. Implement canonical AST dataclasses (including Expr AST and structured Effect).
2. Add to_dict/from_dict and equality semantics for roundtrip tests.
3. Implement a small S-expression (Gemini) parser that produces FunctionSpec (use lark or a simple parser).
4. Build a minimal Python transpiler:
   - Emit type-annotated function
   - Emit precondition checks (from Expr → asserts)
   - Use or generate a small Result runtime
   - Generate unit tests from examples
5. Run a small evaluation on 5–10 HumanEval tasks:
   - Write specs manually for those tasks
   - Transpile and run tests
   - Measure improvement vs direct generation

Open questions & choices to settle soon
--------------------------------------
- Expression language: JSONLogic vs tiny s-expression DSL vs embedding target-language expressions. Recommendation: start with a tiny LISP-like Expr AST (easy to parse and translate).
- Preconditions behavior: assertions (developer/dev mode) vs returning Err values (production). Make this configurable at transpile time.
- Error semantics: enforce Result<T,E> everywhere for consistency, provide an option to map to native exceptions for "idiomatic" targets.
- Naming/casing across targets: adopt canonical snake_case in specs and provide configurable naming transforms per target (snake_case → camelCase).

Security & policy notes
-----------------------
- Add a lint step that flags likely secrets or tokens in examples/metadata.
- Examples may include PII — recommend guidelines to sanitize or redact before public benchmarks.

Offer
-----
I can:
- Add this note file (done by the block that created this file).
- Implement src/llang/ast/nodes.py (dataclasses + Expr AST + serializers) next.
- Implement a small S-expression parser and the first-pass Python transpiler.

If you want me to proceed with implementation, reply with: "Please add nodes.py and parser" or "Please start with nodes.py" and I will produce SEARCH/REPLACE blocks for those files.

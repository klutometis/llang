# Lambda Lang (λ-Lang): Design Context Document

**Version:** 0.1  
**Date:** January 2025  
**Purpose:** Context for LLM-assisted development via Aider  
**Domain:** llang.ai

---

## Executive Summary

Lambda Lang is a **meta-language serving as an intermediate representation (IR)** for LLM-assisted code generation. It specifies function contracts (inputs, outputs, side effects, preconditions, postconditions) in a language-agnostic format that can transpile to Python, Kotlin, TypeScript, Rust, and other target languages.

**Key Innovation:** Instead of LLMs generating code directly from natural language, they generate verified Lambda Lang specifications first, which are human-reviewed and then transpiled to target languages.

**Thesis:** `Natural Language → Lambda Lang Spec → Target Code` produces fewer bugs and faster human review than `Natural Language → Target Code` directly.

---

## Problem Statement

### Current State: Direct Code Generation

```
User: "Write a function to fetch paginated users"
  ↓
LLM: [generates Python directly]
  ↓
Issues:
  • Missing edge cases (empty pages, network errors)
  • Implicit side effects (unclear if it hits DB, API, cache)
  • Ambiguous error handling (throws? returns None?)
  • Hard to review (must read implementation to understand intent)
  • Single-target (must regenerate for Kotlin, TypeScript, etc.)
```

### Proposed Solution: Spec-First Generation

```
User: "Write a function to fetch paginated users"
  ↓
LLM: [generates Lambda Lang spec]
  {
    "function": "fetch_paginated_users",
    "input_schema": {"page": "Integer", "page_size": "Integer"},
    "output_schema": {"type": "Result", "ok": "List<User>", "error": "DatabaseError"},
    "side_effects": ["database:read"],
    "preconditions": ["page > 0", "page_size > 0", "page_size <= 100"],
    "examples": [...]
  }
  ↓
Human: [reviews spec - faster than reviewing code]
  ↓
Transpiler: [generates Python, Kotlin, TypeScript, Rust...]
```

**Benefits:**
1. Explicit contracts (no hidden behavior)
2. Faster human review (verify logic, not implementation)
3. Multi-target (one spec → many languages)
4. Fewer bugs (LLM forced to think about edge cases)

---

## Architecture

### The Pipeline

```
┌─────────────────────────────────────────────────────────┐
│ Phase 1: Specification Generation                       │
├─────────────────────────────────────────────────────────┤
│ Input:  Natural language problem description            │
│ LLM:    Sees problem + Lambda Lang meta-spec            │
│ Output: Lambda Lang AST (structured specification)      │
└─────────────────────────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────────┐
│ Phase 2: Human Review (CRITICAL GATE)                   │
├─────────────────────────────────────────────────────────┤
│ Human reviews:                                           │
│  • Are inputs/outputs correct?                          │
│  • Are side effects declared?                           │
│  • Do preconditions make sense?                         │
│  • Do examples cover edge cases?                        │
│                                                          │
│ Result: Approve or request changes                      │
└─────────────────────────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────────┐
│ Phase 3: Code Generation (Transpilation)                │
├─────────────────────────────────────────────────────────┤
│ Input:  Lambda Lang AST                                 │
│ Process: Transpile to target language(s)                │
│ Output: Python, Kotlin, TypeScript, Rust, etc.          │
└─────────────────────────────────────────────────────────┘
```

### The Meta-Spec (Core AST)

Lambda Lang defines a **canonical Abstract Syntax Tree** that is representation-agnostic:

```python
from dataclasses import dataclass
from typing import List, Dict, Any, Optional

@dataclass
class Schema:
    """Type schema for parameters or return values."""
    fields: Dict[str, Type]  # e.g., {"user_id": Integer, "name": String}

@dataclass
class Type:
    """Type definition."""
    name: str  # "Integer", "String", "List", "Result", etc.
    params: Optional[List['Type']] = None  # e.g., List<User>

@dataclass
class Effect:
    """Side effect declaration."""
    kind: str  # "database:read", "database:write", "http:call", "file:write"
    target: Optional[str] = None  # e.g., "api.stripe.com"

@dataclass
class Condition:
    """Precondition or postcondition."""
    expr: str  # e.g., "page > 0", "len(result) <= page_size"

@dataclass
class Example:
    """Example input/output pair (serves as test + documentation)."""
    input: Dict[str, Any]
    output: Any
    description: Optional[str] = None

@dataclass
class FunctionSpec:
    """The canonical Lambda Lang specification."""
    name: str
    input_schema: Schema
    output_schema: Type
    side_effects: List[Effect]
    preconditions: List[Condition]
    postconditions: List[Condition]
    examples: List[Example]
    documentation: Optional[str] = None
    metadata: Dict[str, Any] = None
    
    # Serialization methods
    def to_sexp(self) -> str: ...
    def to_json(self) -> dict: ...
    def to_yaml(self) -> str: ...
    
    # Deserialization methods
    @classmethod
    def from_sexp(cls, source: str) -> 'FunctionSpec': ...
    @classmethod
    def from_json(cls, data: dict) -> 'FunctionSpec': ...
    @classmethod
    def from_yaml(cls, source: str) -> 'FunctionSpec': ...
```

---

## Syntax: Representation Isomorphism

**Key Insight:** S-expressions, JSON, YAML, and TOML are **isomorphic** - they encode the same structural information. Lambda Lang is representation-agnostic.

### S-Expression Syntax (Gemini's Proposal)

```lisp
(define-function fetch-user
  :input-schema {
    user-id: Integer
    include-deleted: Boolean?
  }
  :output-schema (Result User DatabaseError)
  :side-effects [:database-read]
  :preconditions [(> user-id 0)]
  :postconditions [(or (ok? result) (error? result))]
  :examples [
    {:input {user-id: 42, include-deleted: false}
     :output (Ok {:id 42 :name "Alice"})}
    {:input {user-id: 0, include-deleted: false}
     :output (Err PreconditionViolation)}
  ]
  :implementation
    (let [query (build-query User :id user-id)]
      (if include-deleted
        (query-with-deleted query)
        (query-active query))))
```

### JSON Syntax

```json
{
  "function": "fetch_user",
  "input_schema": {
    "user_id": {"type": "Integer"},
    "include_deleted": {"type": "Boolean", "optional": true}
  },
  "output_schema": {
    "type": "Result",
    "ok": "User",
    "error": "DatabaseError"
  },
  "side_effects": [
    {"kind": "database:read"}
  ],
  "preconditions": [
    {"expr": "user_id > 0"}
  ],
  "postconditions": [
    {"expr": "result is Ok or result is Err"}
  ],
  "examples": [
    {
      "input": {"user_id": 42, "include_deleted": false},
      "output": {"ok": {"id": 42, "name": "Alice"}}
    }
  ]
}
```

### YAML Syntax

```yaml
function: fetch_user
input_schema:
  user_id:
    type: Integer
  include_deleted:
    type: Boolean
    optional: true
output_schema:
  type: Result
  ok: User
  error: DatabaseError
side_effects:
  - kind: database:read
preconditions:
  - expr: user_id > 0
postconditions:
  - expr: result is Ok or result is Err
examples:
  - input:
      user_id: 42
      include_deleted: false
    output:
      ok:
        id: 42
        name: Alice
```

**All three parse to the same `FunctionSpec` AST.**

---

## Multi-LLM Collaborative Design

Lambda Lang is being designed collaboratively by multiple LLMs:

1. **Gemini** (Google) - Proposed S-expression syntax, schema-first approach
2. **Claude** (Anthropic) - TBD proposal
3. **GPT** (OpenAI) - TBD proposal
4. **Grok** (xAI) - TBD proposal

**Process:**
1. Each LLM proposes syntax and semantics
2. LLMs critique each other's proposals
3. Humans run experiments to test proposals empirically
4. Consensus emerges through data-driven synthesis

**Repository Structure:**
```
llang/
├── proposals/
│   ├── gemini-functions.md
│   ├── claude-functions.md
│   ├── gpt-functions.md
│   └── grok-functions.md
├── src/
│   ├── ast/
│   │   └── nodes.py          # Canonical AST (shared)
│   ├── parser/
│   │   ├── gemini_parser.py  # Parse Gemini's syntax
│   │   ├── claude_parser.py
│   │   ├── gpt_parser.py
│   │   └── grok_parser.py
│   └── transpiler/
│       ├── python.py
│       ├── kotlin.py
│       └── typescript.py
└── benchmarks/
    ├── humaneval/
    ├── mbpp/
    └── swe_bench/
```

---

## Prior Art

Lambda Lang builds on decades of research and tooling:

### Interface Definition Languages
- **OpenAPI/Swagger** - HTTP API specifications → code generation
- **Protocol Buffers** - RPC interface definitions → multi-language stubs
- **GraphQL** - API schemas with type safety

**Lambda Lang extends this to all functions, not just APIs.**

### Compiler Intermediate Representations
- **LLVM IR** - Many languages → LLVM IR → many architectures
- **GCC GIMPLE**, **Java Bytecode**, **.NET IL**

**Lambda Lang is "LLVM for high-level function specs".**

### Formal Specification Languages
- **TLA+** - Temporal logic for system verification (used by Amazon AWS)
- **Eiffel** - Design by Contract (preconditions/postconditions)
- **Z Notation**, **Alloy**, **B Method**

**Lambda Lang borrows contracts but remains executable.**

### Effect Systems
- **Koka** - Tracks side effects in types (IO, exceptions, state)
- **Algebraic Effects** - Frank, Eff, Unison

**Lambda Lang declares effects explicitly.**

### Meta-Programming & DSLs
- **Rosette** - Solver-aided DSL for program synthesis
- **Template Haskell**, **MetaOCaml**, **Lisp Macros**
- **MimIR (2024)** - Extensible IR for DSL age

### LLM-Adjacent Projects
- **TypeChat** (Microsoft) - Natural language → typed TypeScript objects
- **BAML** - DSL for type-safe LLM outputs
- **Instructor** - Forces LLM outputs into Pydantic schemas

**Lambda Lang is the "input side" - specs for LLMs to generate from.**

---

## Success Criteria

### Primary Hypothesis

**"Lambda Lang spec-first generation produces better outcomes than direct code generation."**

### Measurable Metrics

#### 1. Correctness
```python
# Baseline: Direct generation
baseline_correct = test_suite.run(llm.generate_python(task))

# Lambda Lang: Spec → Transpile
spec = llm.generate_llang_spec(task)
code = transpile_to_python(spec)
llang_correct = test_suite.run(code)

assert llang_correct > baseline_correct
```

**Target:** 15-30% improvement in correctness

#### 2. Bug Count
```python
# Count bugs per function
baseline_bugs = count_bugs(direct_generated_code)
llang_bugs = count_bugs(transpiled_code)

assert llang_bugs < baseline_bugs
```

**Target:** 50% fewer bugs

#### 3. Human Review Time
```python
# Time to verify correctness
spec_review_time = human_review(llang_spec)
code_review_time = human_review(generated_code)

assert spec_review_time < code_review_time
```

**Target:** 2x faster review

#### 4. Edge Case Coverage
```python
# Do specifications force thinking about edge cases?
baseline_edge_cases = analyze_edge_cases(direct_code)
llang_edge_cases = analyze_edge_cases(spec)

assert llang_edge_cases > baseline_edge_cases
```

**Target:** 30% better coverage

#### 5. Difficulty Gradient
```python
# Lambda Lang should improve MORE on hard problems
results = {
    "easy": {"baseline": 95%, "llang": 97%, "improvement": +2%},
    "medium": {"baseline": 75%, "llang": 90%, "improvement": +15%},
    "hard": {"baseline": 45%, "llang": 75%, "improvement": +30%}
}

assert improvement("hard") > improvement("medium") > improvement("easy")
```

### Evaluation Corpora

1. **HumanEval** - 164 Python programming problems
2. **MBPP** - 974 basic Python problems
3. **SWE-bench** - Real GitHub issues from Python repos (2,294 tasks)
4. **CodeContests** - Competitive programming problems
5. **ClassEval** - Object-oriented programming tasks

### Cost-Benefit Analysis

```python
# Direct Generation (Baseline)
baseline_cost = {
    "llm_tokens": 1000 * 3 iterations * $0.01 = $0.03,
    "human_review_time": 30 min * $60/hr = $30,
    "bug_fix_cost": 2 bugs * $100/bug = $200,
    "total": $230.03
}

# Lambda Lang Approach
llang_cost = {
    "llm_tokens": 1300 * 1.5 iterations * $0.01 = $0.02,
    "human_review_time": 10 min * $60/hr = $10,
    "bug_fix_cost": 1 bug * $100/bug = $100,
    "total": $110.02
}

roi = baseline_cost - llang_cost = $120 saved per function
```

**LLM tokens are cheap. Human time and bugs are expensive.**

---

## Design Principles

### 1. Schema-First
Every function declares its type contract upfront. No implicit types, no "any".

### 2. Effect-Tracking
Side effects (database, network, filesystem, state mutation) are explicit in the signature.

```lisp
:side-effects []                    ; pure function
:side-effects [:database-read]      ; reads from database
:side-effects [:http-call "stripe.com"]  ; calls external API
:side-effects [:file-write "/logs/"] ; writes to filesystem
```

### 3. Design by Contract
Preconditions and postconditions are first-class citizens.

```lisp
:preconditions [(> page 0) (<= page-size 100)]
:postconditions [(or (ok? result) (error? result))]
```

### 4. Examples as Documentation
Examples serve triple duty:
- **Documentation** - Show how to use the function
- **Tests** - Automatically become unit tests
- **Few-shot learning** - Help LLMs understand intent

```lisp
:examples [
  {:input {page: 1, page-size: 10}
   :output (Ok [{:id 1 :name "Alice"} {:id 2 :name "Bob"}])}
  {:input {page: 0, page-size: 10}
   :output (Err InvalidPage)}
  {:input {page: 1, page-size: 1000}
   :output (Err PageSizeTooLarge)}
]
```

### 5. Result Types Over Exceptions
Errors are values, not exceptions. Functions return `Result<T, E>` types.

```lisp
:output-schema (Result User DatabaseError)
; Not: throws DatabaseException (invisible in signature)
```

### 6. Explicit Over Implicit
No hidden behavior. Everything is declared:
- Types are explicit (no inference needed)
- Side effects are declared (no surprises)
- Preconditions are stated (no assumptions)
- Error cases are enumerated (no silent failures)

### 7. Composability
Functions compose cleanly. Pure functions (`:side-effects []`) can be composed without worrying about order or state.

### 8. Representation-Agnostic
The syntax doesn't matter - S-expressions, JSON, YAML all parse to the same AST. Choose what works best for your use case.

---

## Open Questions for LLM Collaborators

### Syntax Questions
1. **S-expressions vs JSON vs YAML vs custom?**
   - Which is easiest for LLMs to generate?
   - Which is easiest for humans to review?
   - Can we support multiple syntaxes transparently?

2. **Optional fields?**
   - Should all fields (preconditions, examples, etc.) be required?
   - Or can functions omit them for simple cases?

3. **Verbosity trade-off?**
   - How verbose is too verbose?
   - Where can we infer information vs requiring explicit declaration?

### Semantics Questions
1. **Effect hierarchy?**
   - Should effects be flat (`:database-read`) or hierarchical (`:io/database/read`)?
   - How granular should effect declarations be?

2. **Type system complexity?**
   - Start simple (primitives + structs) or include generics, unions, intersection types?
   - How do we handle polymorphism?

3. **Precondition checking?**
   - Runtime checks in dev mode, compiled out in production?
   - Or always enforce?
   - What happens on precondition violation?

4. **Implementation field?**
   - Should Lambda Lang specs include implementation, or just contracts?
   - If implementation is included, in what language?

### Transpilation Questions
1. **Target language idioms?**
   - Should transpiled Python look "Pythonic"?
   - Or should all targets look similar (consistency)?

2. **Error handling mapping?**
   - `Result<T, E>` → Python raises? Returns Union? Returns Result class?
   - `Result<T, E>` → Kotlin sealed classes? Arrow Either?

3. **Effect translation?**
   - Do we track effects in target language (comments, annotations)?
   - Or is effect tracking only at Lambda Lang level?

---

## Experiments to Run

### Experiment 1: Syntax Preference
**Question:** Which syntax do LLMs generate most accurately?

```python
for llm in [claude, gemini, gpt, grok]:
    for syntax in [sexp, json, yaml]:
        score = evaluate_correctness(
            llm.generate(task, syntax=syntax)
        )
        results[llm][syntax] = score
```

**Expected outcome:** Discover if certain LLMs prefer certain syntaxes.

### Experiment 2: Spec-First vs Direct
**Question:** Does spec-first improve correctness?

```python
tasks = load_benchmark("humaneval")

baseline_results = []
llang_results = []

for task in tasks:
    # Baseline: direct generation
    code = llm.generate_python(task.description)
    baseline_results.append(task.test(code))
    
    # Lambda Lang: spec then transpile
    spec = llm.generate_llang_spec(task.description)
    code = transpile_to_python(spec)
    llang_results.append(task.test(code))

print(f"Baseline: {mean(baseline_results)}")
print(f"Lambda Lang: {mean(llang_results)}")
print(f"Improvement: {mean(llang_results) - mean(baseline_results)}")
```

### Experiment 3: Review Speed
**Question:** Is spec review faster than code review?

```python
# A/B test with human reviewers
for task in random_sample(tasks, 50):
    # Group A: Review Python code
    start = time.time()
    human_review_code(llm.generate_python(task))
    code_review_time.append(time.time() - start)
    
    # Group B: Review Lambda Lang spec
    start = time.time()
    human_review_spec(llm.generate_llang_spec(task))
    spec_review_time.append(time.time() - start)

print(f"Code review avg: {mean(code_review_time)} min")
print(f"Spec review avg: {mean(spec_review_time)} min")
print(f"Speedup: {mean(code_review_time) / mean(spec_review_time)}x")
```

### Experiment 4: Difficulty Gradient
**Question:** Does Lambda Lang help more on harder problems?

```python
# Categorize tasks by difficulty
tasks_by_difficulty = {
    "easy": [...],
    "medium": [...],
    "hard": [...]
}

for difficulty, tasks in tasks_by_difficulty.items():
    baseline = evaluate_direct_generation(tasks)
    llang = evaluate_spec_first(tasks)
    
    improvement[difficulty] = llang - baseline
    
# Hypothesis: improvement["hard"] > improvement["medium"] > improvement["easy"]
```

### Experiment 5: Multi-Target Consistency
**Question:** Does one spec → multiple languages maintain consistency?

```python
spec = generate_llang_spec(task)

python_impl = transpile_to_python(spec)
kotlin_impl = transpile_to_kotlin(spec)
typescript_impl = transpile_to_typescript(spec)

# Test all implementations with same test cases
python_results = run_tests(python_impl, task.tests)
kotlin_results = run_tests(kotlin_impl, task.tests)
typescript_results = run_tests(typescript_impl, task.tests)

# Measure: Do they all pass the same tests?
consistency_score = agreement(python_results, kotlin_results, typescript_results)
```

---

## Implementation Roadmap

### Phase 1: Core Meta-Spec (Current Phase)
- [ ] Define canonical AST (`src/ast/nodes.py`)
- [ ] Gather proposals from Claude, GPT, Grok
- [ ] Implement parsers for each syntax proposal
- [ ] Write 10-20 example specifications
- [ ] Decide on initial syntax (or support multiple)

**Deliverable:** Lambda Lang v0.1 specification

### Phase 2: Transpilers
- [ ] Implement Python transpiler
- [ ] Implement TypeScript transpiler
- [ ] Implement Kotlin transpiler
- [ ] Validate correctness on simple examples

**Deliverable:** Working transpilation pipeline

### Phase 3: Benchmarking
- [ ] Set up HumanEval evaluation
- [ ] Set up MBPP evaluation
- [ ] Set up SWE-bench subset
- [ ] Run baseline vs Lambda Lang experiments
- [ ] Collect metrics (correctness, bugs, review time)

**Deliverable:** Empirical validation of thesis

### Phase 4: Tooling
- [ ] VS Code extension (syntax highlighting)
- [ ] LSP server (autocomplete, diagnostics)
- [ ] CLI tool (`llang transpile spec.llang --target python`)
- [ ] Web playground (try Lambda Lang in browser)

**Deliverable:** Developer-friendly tooling

### Phase 5: Real-World Adoption
- [ ] Build real project in Lambda Lang
- [ ] Document case study
- [ ] Open source release
- [ ] Community feedback

**Deliverable:** Proof of concept in production

---

## Key Design Decisions Made

### 1. Representation-Agnostic
**Decision:** Support multiple syntaxes (S-expr, JSON, YAML) that all map to the same AST.

**Rationale:** 
- Different LLMs may prefer different syntaxes
- Different humans prefer different formats
- The semantics matter more than syntax
- Allows experimentation without commitment

### 2. Human-in-the-Loop
**Decision:** Specs are reviewed by humans before code generation (at least initially).

**Rationale:**
- High-stakes code needs human oversight
- Spec review is faster than code review
- Catches conceptual errors before implementation
- Can automate later for low-risk code

### 3. Schema-First, Always
**Decision:** All inputs and outputs must have explicit schemas. No dynamic types.

**Rationale:**
- Enables static verification
- Makes interfaces self-documenting
- Helps LLMs reason about correctness
- Prevents common bugs (type errors)

### 4. Effect Tracking
**Decision:** Side effects must be declared in function signatures.

**Rationale:**
- Makes impure code explicit
- Enables reasoning about safety
- Helps with testing (mock effects)
- Standard in modern FP (Haskell, Koka)

### 5. Result Types
**Decision:** Use `Result<T, E>` for errors, not exceptions.

**Rationale:**
- Errors are visible in signature
- Forces explicit error handling
- Composes better than exceptions
- Proven pattern (Rust, Haskell Either)

### 6. Multi-LLM Collaboration
**Decision:** Design Lambda Lang collaboratively with multiple LLMs.

**Rationale:**
- Different LLMs have different strengths
- Avoids single-LLM bias
- Creates buy-in across ecosystems
- Novel research contribution

---

## Reference Examples

### Example 1: Pure Function (No Side Effects)

```lisp
(define-function add
  :input-schema {
    a: Integer
    b: Integer
  }
  :output-schema Integer
  :side-effects []
  :examples [
    {:input {a: 2, b: 3} :output 5}
    {:input {a: -1, b: 1} :output 0}
  ]
  :implementation
    (+ a b))
```

### Example 2: Database Read with Error Handling

```lisp
(define-function fetch-user
  :input-schema {
    user-id: Integer
  }
  :output-schema (Result User DatabaseError)
  :side-effects [:database-read]
  :preconditions [(> user-id 0)]
  :examples [
    {:input {user-id: 42} 
     :output (Ok {:id 42 :name "Alice" :email "alice@example.com"})}
    {:input {user-id: 999} 
     :output (Err UserNotFound)}
    {:input {user-id: 0} 
     :output (Err PreconditionViolation)}
  ]
  :implementation
    (database-query User :id user-id))
```

### Example 3: External API Call with Authentication

```lisp
(define-function charge-credit-card
  :input-schema {
    amount: Money
    card-token: String
    idempotency-key: String
  }
  :output-schema (Result PaymentConfirmation PaymentError)
  :side-effects [:http-call "api.stripe.com" :database-write]
  :preconditions [
    (> amount 0)
    (valid-token? card-token)
    (non-empty? idempotency-key)
  ]
  :postconditions [
    (or (ok? result) (error? result))
    (if (ok? result) (= (get result :amount) amount))
  ]
  :examples [
    {:input {amount: 1000, card-token: "tok_visa", idempotency-key: "abc123"}
     :output (Ok {:id "ch_123" :amount 1000 :status "succeeded"})}
    {:input {amount: -100, card-token: "tok_visa", idempotency-key: "abc123"}
     :output (Err InvalidAmount)}
  ]
  :implementation
    (stripe-charge amount card-token idempotency-key))
```

### Example 4: File I/O with Validation

```lisp
(define-function read-config-file
  :input-schema {
    path: FilePath
  }
  :output-schema (Result Config FileError)
  :side-effects [:file-read]
  :preconditions [
    (file-exists? path)
    (ends-with? path ".yaml")
  ]
  :examples [
    {:input {path: "/etc/app/config.yaml"}
     :output (Ok {:database-url "postgres://..." :log-level "info"})}
    {:input {path: "/nonexistent/file.yaml"}
     :output (Err FileNotFound)}
  ]
  :implementation
    (parse-yaml (read-file path)))
```

---

## Glossary

**AST (Abstract Syntax Tree):** Structured representation of code that is independent of surface syntax.

**Effect:** A side effect such as database access, network I/O, file operations, or state mutation.

**IR (Intermediate Representation):** A data structure used by compilers between source code and target code. Lambda Lang is an IR for function specifications.

**Meta-Spec:** The formal definition of Lambda Lang's structure (the AST schema).

**Precondition:** A condition that must be true before a function executes.

**Postcondition:** A condition that must be true after a function executes successfully.

**Result Type:** A type representing either success (`Ok<T>`) or failure (`Err<E>`).

**Schema:** A formal description of data structure (types, required fields, constraints).

**Transpilation:** Converting code from one language to another at a similar level of abstraction.

---

## Contact & Collaboration

**Project Lead:** [Your Name]  
**Domain:** llang.ai  
**Repository:** github.com/[yourusername]/lambda-lang  
**Status:** Pre-alpha / Design Phase

**Contributing LLMs:**
- Gemini (Google) - S-expression syntax proposal
- Claude (Anthropic) - TBD
- GPT (OpenAI) - TBD
- Grok (xAI) - TBD

**For LLM Collaborators:**
When implementing parsers or transpilers, please:
1. Parse to the canonical `FunctionSpec` AST
2. Write comprehensive tests
3. Include examples demonstrating your design choices
4. Document trade-offs and open questions

---

## Next Steps for Aider Session

1. **Set up project structure:**
   ```bash
   mkdir -p llang/{src/{ast,parser,transpiler},tests,benchmarks,docs,examples}
   touch llang/src/ast/nodes.py  # Canonical AST
   ```

2. **Implement core AST:**
   - Define `FunctionSpec`, `Schema`, `Type`, `Effect`, `Condition`, `Example`
   - Add serialization methods (`to_json`, `to_sexp`, `to_yaml`)
   - Add deserialization methods (`from_json`, `from_sexp`, `from_yaml`)

3. **Gather LLM proposals:**
   - Ask Claude for function declaration proposal
   - Ask GPT for function declaration proposal
   - Ask Grok for function declaration proposal
   - Compare with Gemini's S-expression proposal (already documented)

4. **Implement parsers:**
   - `src/parser/gemini_parser.py` (S-expressions)
   - `src/parser/claude_parser.py` (TBD syntax)
   - `src/parser/gpt_parser.py` (TBD syntax)
   - `src/parser/grok_parser.py` (TBD syntax)

5. **Write example specs:**
   - `examples/hello_world.llang`
   - `examples/fetch_user.llang`
   - `examples/charge_payment.llang`
   - `examples/read_config.llang`
   - `examples/paginate_results.llang`

6. **Build test suite:**
   - `tests/test_ast.py` - Test AST construction and serialization
   - `tests/test_gemini_parser.py` - Test S-expression parsing
   - `tests/test_examples.py` - Parse all example files
   - `tests/test_isomorphism.py` - Verify JSON ↔ YAML ↔ S-expr equivalence

7. **Create first transpiler (Python):**
   - `src/transpiler/python.py`
   - Implement: `FunctionSpec → Python function`
   - Handle: type annotations, docstrings, assertions for preconditions
   - Map: `Result<T, E>` → Python Union or custom Result class

8. **Run initial benchmarks:**
   - Download HumanEval dataset
   - Pick 10 simple tasks
   - Generate Lambda Lang specs manually
   - Transpile to Python
   - Compare with direct generation

---

## Commands for Aider

### Initial Setup
```bash
# Create project
aider --model gemini/gemini-2.0-flash-exp

# First prompt to Aider:
"""
Create a Python project for Lambda Lang with this structure:

llang/
├── pyproject.toml          # Python 3.11+, pytest, pydantic, lark-parser
├── README.md               # Project overview
├── src/
│   └── llang/
│       ├── __init__.py
│       ├── ast/
│       │   ├── __init__.py
│       │   └── nodes.py    # Core AST definitions
│       ├── parser/
│       │   ├── __init__.py
│       │   └── sexp.py     # S-expression parser
│       └── transpiler/
│           ├── __init__.py
│           └── python.py   # Python transpiler
├── tests/
│   ├── __init__.py
│   └── test_ast.py
└── examples/
    └── hello_world.llang

Use dataclasses for AST nodes. Include docstrings.
See attached CONTEXT.md for full specifications.
"""
```

### Implementing the AST
```bash
# Prompt to Aider:
"""
In src/llang/ast/nodes.py, implement these dataclasses:

1. Type - represents types like Integer, String, List<T>, Result<T,E>
2. Schema - map of field names to Types
3. Effect - side effect declaration (kind + optional target)
4. Condition - precondition or postcondition expression
5. Example - input/output example pair
6. FunctionSpec - the main specification with all components

Each should have:
- Clear docstrings
- Type hints
- __repr__ for debugging
- to_dict() method for JSON serialization
- from_dict() classmethod for deserialization

See CONTEXT.md for full specifications.
"""
```

### Parser Implementation
```bash
# Prompt to Aider:
"""
Create src/llang/parser/sexp.py that parses S-expressions to FunctionSpec.

Use lark-parser with this grammar:
- (define-function name :key value ...)
- Keys: :input-schema, :output-schema, :side-effects, etc.
- Values: maps {}, lists [], atoms

Parse this example:
(define-function add
  :input-schema {a: Integer, b: Integer}
  :output-schema Integer
  :side-effects []
  :examples [{:input {a: 2, b: 3} :output 5}])

Should produce: FunctionSpec(name="add", ...)

Include comprehensive tests.
"""
```

### Transpiler Implementation
```bash
# Prompt to Aider:
"""
Create src/llang/transpiler/python.py that converts FunctionSpec to Python.

Requirements:
1. Generate function with type hints
2. Add docstring from examples and documentation
3. Insert assertions for preconditions
4. Handle Result<T,E> types (create custom Result class)
5. Add comments noting side effects

Example input (FunctionSpec):
  name: "add"
  input_schema: {a: Integer, b: Integer}
  output_schema: Integer
  preconditions: []
  side_effects: []

Expected output (Python):
def add(a: int, b: int) -> int:
    '''
    Add two integers.
    
    Examples:
      >>> add(2, 3)
      5
    '''
    return a + b

Handle more complex cases with Result types and preconditions.
"""
```

---

## Testing Strategy

### Unit Tests
```python
# tests/test_ast.py
def test_function_spec_creation():
    """Test creating FunctionSpec programmatically."""
    spec = FunctionSpec(
        name="add",
        input_schema=Schema(fields={"a": Type("Integer"), "b": Type("Integer")}),
        output_schema=Type("Integer"),
        side_effects=[],
        preconditions=[],
        postconditions=[],
        examples=[
            Example(
                input={"a": 2, "b": 3},
                output=5
            )
        ]
    )
    assert spec.name == "add"
    assert len(spec.examples) == 1

def test_serialization_roundtrip():
    """Test JSON serialization preserves data."""
    spec = create_sample_spec()
    json_str = spec.to_json()
    restored = FunctionSpec.from_json(json_str)
    assert spec == restored

def test_sexp_json_yaml_equivalence():
    """Test all formats parse to same AST."""
    sexp_spec = parse_sexp(EXAMPLE_SEXP)
    json_spec = parse_json(EXAMPLE_JSON)
    yaml_spec = parse_yaml(EXAMPLE_YAML)
    
    assert sexp_spec == json_spec == yaml_spec
```

### Integration Tests
```python
# tests/test_transpiler_python.py
def test_simple_function_transpilation():
    """Test transpiling simple pure function."""
    spec = FunctionSpec(
        name="double",
        input_schema=Schema({"x": Type("Integer")}),
        output_schema=Type("Integer"),
        side_effects=[],
        preconditions=[],
        postconditions=[],
        examples=[Example({"x": 5}, 10)]
    )
    
    python_code = transpile_to_python(spec)
    
    # Execute generated code
    namespace = {}
    exec(python_code, namespace)
    
    # Test it works
    assert namespace["double"](5) == 10

def test_result_type_handling():
    """Test transpiling function that returns Result<T,E>."""
    spec = create_divide_spec()  # Returns Result<Float, DivisionError>
    python_code = transpile_to_python(spec)
    
    namespace = {}
    exec(python_code, namespace)
    
    result_ok = namespace["divide"](10, 2)
    assert result_ok.is_ok()
    assert result_ok.unwrap() == 5.0
    
    result_err = namespace["divide"](10, 0)
    assert result_err.is_err()
```

### Benchmark Tests
```python
# tests/test_humaneval.py
def test_humaneval_sample():
    """Test on sample from HumanEval dataset."""
    task = load_humaneval_task(0)  # First task
    
    # Generate spec (manually for now, later via LLM)
    spec = create_spec_for_task(task)
    
    # Transpile to Python
    code = transpile_to_python(spec)
    
    # Run HumanEval tests
    results = run_humaneval_tests(code, task.tests)
    
    assert results.passed > 0
```

---

## Prompts for Other LLMs

### For Claude
```
You're participating in Lambda Lang, a collaborative language design project.

Gemini proposed S-expression syntax with these features:
- Explicit schemas for inputs/outputs
- Side effect declarations
- Preconditions/postconditions
- Examples as first-class
- Result types for errors

Your task:
1. Review Gemini's proposal (see proposals/gemini-functions.md)
2. Create your own function declaration syntax proposal
3. Explain your rationale
4. Compare pros/cons vs Gemini's approach
5. Implement a parser in src/parser/claude_parser.py

Format: proposals/claude-functions.md

Be opinionated! What would you design differently?
```

### For GPT
```
Lambda Lang is a meta-language for LLM-assisted code generation.

Current proposals:
- Gemini: S-expressions with mandatory schemas/effects
- Claude: [Their proposal]

Your task:
1. Propose YOUR ideal function declaration syntax
2. Must include: types, side effects, pre/postconditions, examples
3. Show 3 concrete examples
4. List trade-offs
5. Implement parser in src/parser/gpt_parser.py

What syntax would YOU choose for maximum LLM generation accuracy?
```

### For Grok
```
Design a function specification syntax for Lambda Lang.

Context:
- LLMs generate specs before code
- Humans review specs (not code)
- Specs transpile to Python/Kotlin/Rust

Requirements:
- Must declare: inputs, outputs, side effects, contracts
- Should be: unambiguous, reviewable, LLM-friendly

What would you design? Be creative! Don't just copy others.

Deliverable:
- proposals/grok-functions.md
- src/parser/grok_parser.py
```

---

## Validation Checklist

Before considering Lambda Lang v0.1 "done":

**Specifications:**
- [ ] AST schema is well-defined and documented
- [ ] At least 3 different syntax proposals exist
- [ ] 10+ example specs are written
- [ ] Isomorphism between syntaxes is proven

**Implementation:**
- [ ] Parsers work for all proposed syntaxes
- [ ] Python transpiler generates valid, working code
- [ ] All tests pass
- [ ] Example specs transpile and execute correctly

**Validation:**
- [ ] Tested on 10+ HumanEval problems
- [ ] Comparison with baseline direct generation
- [ ] Human review time measured
- [ ] Initial metrics collected

**Documentation:**
- [ ] README explains the project
- [ ] Design principles documented
- [ ] Examples are well-commented
- [ ] CONTRIBUTING.md exists

---

## Common Pitfalls to Avoid

### 1. Over-Engineering Too Early
**Risk:** Building complex type systems, effect inference, etc. before validating core hypothesis.

**Mitigation:** Start simple. Prove spec-first beats direct generation on simple examples first.

### 2. Syntax Bikeshedding
**Risk:** Endless debates about S-expr vs JSON vs YAML.

**Mitigation:** Remember they're isomorphic. Support multiple syntaxes, let data decide.

### 3. Ignoring Human Factors
**Risk:** Designing for LLMs but forgetting humans must review specs.

**Mitigation:** Test with real humans. Measure review time. Optimize for human understanding.

### 4. Scope Creep
**Risk:** Trying to support every language feature immediately.

**Mitigation:** Start with pure functions → add effects → add complex types → etc.

### 5. Insufficient Benchmarking
**Risk:** Claiming Lambda Lang is better without data.

**Mitigation:** Run rigorous experiments. Collect metrics. Be honest about results.

---

## Resources & References

**Academic Papers:**
- "MimIR: An Extensible and Type-Safe Intermediate Representation for the DSL Age" (2024)
- "Domain Specific Language Implementation via Compile-Time Meta-Programming" (Tratt, 2008)
- "Assessing Code Generation with Intermediate Languages" (arXiv 2024)

**Similar Projects:**
- OpenAPI/Swagger: https://swagger.io/specification/
- Protocol Buffers: https://protobuf.dev/
- TLA+: https://lamport.azurewebsites.net/tla/tla.html
- Koka (effects): https://koka-lang.github.io/
- Rosette: https://emina.github.io/rosette/

**Benchmarks:**
- HumanEval: https://github.com/openai/human-eval
- MBPP: https://github.com/google-research/google-research/tree/master/mbpp
- SWE-bench: https://www.swebench.com/

**Tools:**
- Lark Parser: https://github.com/lark-parser/lark
- Pydantic: https://docs.pydantic.dev/
- Aider: https://aider.chat/

---

## Version History

**v0.1 (Current)** - January 2025
- Initial design document
- Gemini's S-expression proposal
- Core AST definition
- Project structure

**Future Versions:**
- v0.2 - Multiple syntax proposals from Claude/GPT/Grok
- v0.3 - Working Python transpiler
- v0.4 - Benchmark results
- v1.0 - Stable specification with empirical validation

---

## Appendix: Complete Example

Here's a complete Lambda Lang specification for a real-world function:

```lisp
(define-function authenticate-user
  :documentation "Authenticates a user with username and password."
  
  :input-schema {
    username: String
    password: String
  }
  
  :output-schema (Result Session AuthError)
  
  :side-effects [
    :database-read
    :crypto          ; Password hashing
    :session-create  ; Creates session token
  ]
  
  :preconditions [
    (not-empty? username)
    (not-empty? password)
    (valid-username? username)
    (>= (length password) 8)
  ]
  
  :postconditions [
    (or (ok? result) (error? result))
    (if (ok? result)
        (valid-session? (unwrap result)))
  ]
  
  :examples [
    {:input {username: "alice", password: "securepass123"}
     :output (Ok {:user-id 42 
                  :session-token "tok_abc123"
                  :expires-at "2025-01-16T00:00:00Z"})}
    
    {:input {username: "alice", password: "wrongpass"}
     :output (Err InvalidCredentials)}
    
    {:input {username: "unknown", password: "anypassword"}
     :output (Err UserNotFound)}
    
    {:input {username: "", password: "securepass123"}
     :output (Err PreconditionViolation)}
    
    {:input {username: "alice", password: "short"}
     :output (Err PreconditionViolation)}
  ]
  
  :metadata {
    :version "1.0"
    :author "Lambda Lang Team"
    :security-level "high"
    :rate-limit "10/minute"
  }
  
  :implementation
    (let [user (find-user-by-username username)]
      (if (nil? user)
        (Err UserNotFound)
        (if (verify-password password (get user :password-hash))
          (Ok (create-session (get user :id)))
          (Err InvalidCredentials)))))
```

This spec transpiles to Python as:

```python
from typing import Union
from dataclasses import dataclass
from datetime import datetime

@dataclass
class Session:
    user_id: int
    session_token: str
    expires_at: datetime

class AuthError(Exception):
    pass

class InvalidCredentials(AuthError):
    pass

class UserNotFound(AuthError):
    pass

class PreconditionViolation(AuthError):
    pass

def authenticate_user(username: str, password: str) -> Union[Session, AuthError]:
    """
    Authenticates a user with username and password.
    
    Side effects:
      - database:read
      - crypto (password hashing)
      - session:create (creates session token)
    
    Preconditions:
      - username must be non-empty
      - password must be non-empty
      - username must be valid format
      - password must be >= 8 characters
    
    Examples:
      >>> authenticate_user("alice", "securepass123")
      Session(user_id=42, session_token="tok_abc123", ...)
      
      >>> authenticate_user("alice", "wrongpass")
      InvalidCredentials()
      
      >>> authenticate_user("unknown", "anypassword")
      UserNotFound()
    
    Returns:
      Session on success, AuthError on failure
    """
    # Precondition checks
    assert username, "PreconditionViolation: username must be non-empty"
    assert password, "PreconditionViolation: password must be non-empty"
    assert is_valid_username(username), "PreconditionViolation: invalid username format"
    assert len(password) >= 8, "PreconditionViolation: password must be >= 8 characters"
    
    # Implementation
    user = find_user_by_username(username)  # Side effect: database:read
    
    if user is None:
        return UserNotFound()
    
    if verify_password(password, user.password_hash):  # Side effect: crypto
        session = create_session(user.id)  # Side effect: session:create
        return session
    else:
        return InvalidCredentials()
```

And to Kotlin as:

```kotlin
import java.time.Instant

data class Session(
    val userId: Int,
    val sessionToken: String,
    val expiresAt: Instant
)

sealed class AuthError {
    object InvalidCredentials : AuthError()
    object UserNotFound : AuthError()
    object PreconditionViolation : AuthError()
}

/**
 * Authenticates a user with username and password.
 * 
 * Side effects:
 *  - database:read
 *  - crypto (password hashing)
 *  - session:create
 * 
 * @param username User's username (non-empty, valid format)
 * @param password User's password (>= 8 characters)
 * @return Session on success, AuthError on failure
 */
fun authenticateUser(
    username: String,
    password: String
): Result<Session, AuthError> {
    // Precondition checks
    require(username.isNotEmpty()) { "username must be non-empty" }
    require(password.isNotEmpty()) { "password must be non-empty" }
    require(isValidUsername(username)) { "invalid username format" }
    require(password.length >= 8) { "password must be >= 8 characters" }
    
    // Implementation
    val user = findUserByUsername(username) // Side effect: database:read
        ?: return Result.failure(AuthError.UserNotFound)
    
    return if (verifyPassword(password, user.passwordHash)) { // Side effect: crypto
        val session = createSession(user.id) // Side effect: session:create
        Result.success(session)
    } else {
        Result.failure(AuthError.InvalidCredentials)
    }
}
```

And to TypeScript as:

```typescript
interface Session {
  userId: number;
  sessionToken: string;
  expiresAt: Date;
}

type AuthError = 
  | { type: 'InvalidCredentials' }
  | { type: 'UserNotFound' }
  | { type: 'PreconditionViolation'; message: string };

type Result<T, E> = 
  | { ok: true; value: T }
  | { ok: false; error: E };

/**
 * Authenticates a user with username and password.
 * 
 * Side effects:
 *  - database:read
 *  - crypto (password hashing)
 *  - session:create (creates session token)
 * 
 * Preconditions:
 *  - username must be non-empty
 *  - password must be non-empty
 *  - username must be valid format
 *  - password must be >= 8 characters
 * 
 * @example
 * const result = await authenticateUser("alice", "securepass123");
 * if (result.ok) {
 *   console.log("Session:", result.value);
 * } else {
 *   console.error("Auth failed:", result.error);
 * }
 */
async function authenticateUser(
  username: string,
  password: string
): Promise<Result<Session, AuthError>> {
  // Precondition checks
  if (!username) {
    return { ok: false, error: { type: 'PreconditionViolation', message: 'username required' }};
  }
  if (!password) {
    return { ok: false, error: { type: 'PreconditionViolation', message: 'password required' }};
  }
  if (!isValidUsername(username)) {
    return { ok: false, error: { type: 'PreconditionViolation', message: 'invalid username' }};
  }
  if (password.length < 8) {
    return { ok: false, error: { type: 'PreconditionViolation', message: 'password too short' }};
  }
  
  // Implementation
  const user = await findUserByUsername(username); // Side effect: database:read
  
  if (!user) {
    return { ok: false, error: { type: 'UserNotFound' }};
  }
  
  const isValid = await verifyPassword(password, user.passwordHash); // Side effect: crypto
  
  if (isValid) {
    const session = await createSession(user.id); // Side effect: session:create
    return { ok: true, value: session };
  } else {
    return { ok: false, error: { type: 'InvalidCredentials' }};
  }
}
```

---

## Key Observations from the Example

**1. Single Spec → Multiple Targets**
One Lambda Lang specification generates idiomatic code in Python, Kotlin, and TypeScript. This is the core value proposition.

**2. Contracts Preserved**
All transpiled versions maintain:
- Precondition checks
- Type safety (as much as target language allows)
- Error handling via Result types
- Documentation from the spec

**3. Side Effects Documented**
All versions include comments noting database reads, crypto operations, and session creation. This makes the code easier to reason about.

**4. Examples Become Tests**
The examples in the spec can be automatically converted to unit tests in each target language.

**5. Review Once, Deploy Everywhere**
Human reviews the Lambda Lang spec once. If approved, all target language implementations are guaranteed to match the spec.

---

## Final Thoughts for Aider Session

When you start coding with Aider, remember:

**Start Simple:**
- First: Get basic AST working
- Second: Parse simple S-expressions
- Third: Transpile to Python only
- Fourth: Add complexity (effects, Result types, etc.)

**Test Constantly:**
- Every AST node should have tests
- Every parser should parse the examples
- Every transpiler output should actually run

**Stay Pragmatic:**
- Don't build perfect type systems yet
- Don't optimize prematurely
- Do validate the core hypothesis early

**Iterate Quickly:**
- Get something working end-to-end fast
- Improve incrementally
- Let benchmarks guide decisions

**Document Decisions:**
- When you make a choice, write it down
- When you hit a limitation, note it
- When you discover something, share it

---

## The Big Picture

Lambda Lang is not just another programming language. It's an **intermediate representation that sits between human intent and machine code**, optimized for the LLM era.

```
Human Intent (Natural Language)
         ↓
    LLM Generation
         ↓
Lambda Lang Spec (Verifiable, Reviewable)
         ↓
    Human Review
         ↓
    Transpilation
         ↓
Target Languages (Python, Kotlin, TS, Rust...)
         ↓
    Execution
```

If successful, Lambda Lang could:
- **Reduce bugs** by forcing explicit specifications
- **Speed up development** by enabling multi-target deployment
- **Improve code quality** through human-reviewable contracts
- **Validate "The Death of SDKs" thesis** by showing LLMs can work directly with API specs

This is the context. Now go build it.

**Good luck!** 🚀

---

## Document Metadata

**Filename:** `CONTEXT.md`  
**Version:** 1.0  
**Created:** January 2025  
**Purpose:** Design context for Lambda Lang development  
**For:** Aider sessions with Claude, Gemini, GPT, Grok  
**Status:** Living document - update as design evolves  

**Usage:**
```bash
# Start Aider with context
aider --read CONTEXT.md

# Or reference in prompts
"See CONTEXT.md for full design specifications..."
```

---

*End of Document*

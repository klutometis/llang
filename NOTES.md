# Lambda Lang Implementation Notes

## Critical Clarification: What Lambda Lang Actually Does

**Lambda Lang is NOT a full code generator.**

It is a **thinking clarification tool** and **reviewable intermediate format** that helps improve the code generation process.

### The Actual Purpose

Lambda Lang helps:
1. **LLMs clarify their thinking** - Structured format forces clearer planning
2. **Humans review plans** - Review contracts before implementation
3. **Generate scaffolding** - Types, tests, and stubs (NOT implementation logic)

### What the Transpiler Actually Generates

```python
def charge_credit_card(...) -> Result[...]:
    """Documentation from spec"""
    
    # Preconditions (from spec)
    assert amount > 0, "amount must be positive"
    
    # TODO: Implement function logic
    raise NotImplementedError("Implement charge_credit_card")
    
# test_charge_credit_card.py (from examples in spec)
def test_successful_charge():
    # Complete test cases generated from spec examples
    ...
```

**Key point:** Notice `raise NotImplementedError` - it's a STUB, not an implementation!

### The Complete Flow

```
1. Problem → LLM + SPEC.md → .llang spec
   (LLM clarifies its thinking in structured format)

2. Human reviews .llang
   (Does this plan make sense? Catch logic errors early)

3. Transpiler generates scaffold:
   - Type signatures ✅
   - Precondition checks ✅
   - Documentation ✅
   - Test suite (from examples) ✅
   - Function stub with NotImplementedError ✅
   - Implementation logic ❌ (NOT generated)

4. Implementation (separate step):
   a) Human implements the function body, OR
   b) LLM generates implementation code (with spec as context)
```

### The Hypothesis

**Two-step approach:**
```
Natural Language → Spec → Code
```

is **better** than:

```
Natural Language → Code (direct)
```

**Why?**
- The spec forces clearer thinking upfront
- Humans can catch logic errors before implementation
- LLMs have a clearer target when generating implementation
- Tests are defined before code (TDD approach)

### What Lambda Lang Is NOT

❌ An automatic implementation generator  
❌ A compiler that produces working code from specs  
❌ A replacement for actual coding

### What Lambda Lang IS

✅ A specification language for function contracts  
✅ A pre-flight planning step before implementation  
✅ A reviewable intermediate artifact  
✅ A scaffold generator (types + tests + stubs)  
✅ A tool to improve LLM code generation quality

---

**Mental Model:** Think of Lambda Lang like architectural blueprints:
- Blueprints specify WHAT to build (like .llang specs)
- Builders still implement HOW to build it (the actual code)
- But blueprints make the building process clearer and more reliable

---

## Future Enhancement: LLM Orchestration Layer

**Status:** Deferred until core implementation is working. Get something simple working first!

### The Vision

Enable flexible LLM selection at each stage of the pipeline:

```bash
# Simple (v0.1): Single LLM for both stages
llang generate "charge a credit card" --llm=claude

# Enhanced: Different LLMs per stage
llang generate "charge a credit card" \
  --spec-llm=claude \
  --code-llm=gpt-4

# Advanced: Mixture of Experts (MoE)
llang generate "charge a credit card" \
  --spec-llm=ensemble:claude,gpt4,gemini \
  --synthesis-llm=claude \
  --code-llm=gpt-4
```

### Architecture Overview

**LLM Provider Abstraction:**
```python
class LLMProvider(ABC):
    async def generate(self, prompt: str, context: dict) -> str: ...

class ClaudeProvider(LLMProvider): ...
class GPT4Provider(LLMProvider): ...
class GeminiProvider(LLMProvider): ...
```

**Stage-Specific Generators:**
- `SpecGenerator`: Problem → .llang spec
- `CodeGenerator`: Spec → Implementation
- `EnsembleGenerator`: Run multiple LLMs, synthesize results

**CLI Commands:**
- `llang generate-spec` - Problem → spec (single LLM)
- `llang implement` - Spec → code (single LLM)
- `llang generate` - Full pipeline with configurable LLMs
- `llang compare` - Compare baseline vs spec-first approaches

### Implementation Phases

**Phase 1 (Week 2): Core - No LLMs**
- AST dataclasses
- Markdown parser  
- Scaffold generator (deterministic)
- **Goal:** Hand-written specs → working scaffolds

**Phase 2 (Week 2.5): Single LLM Integration**
- LLM provider abstraction
- One provider (e.g., Claude)
- `llang generate-spec` command
- **Goal:** Problem → spec → scaffold with one LLM

**Phase 3 (Week 3): Multi-LLM Support**
- Add GPT-4, Gemini providers
- Configurable LLMs per stage
- **Goal:** Flexible LLM selection

**Phase 4 (Week 4+): MoE/Ensemble** *(Optional, if validation shows value)*
- Ensemble generator
- Synthesis prompts
- Comparative evaluation
- **Goal:** Best-of-breed spec generation

### Why Defer This?

1. **Validate the core hypothesis first** - Does spec-first improve code quality?
2. **YAGNI principle** - Don't build complexity we might not need
3. **Learn from Phase 1** - Real usage will inform what LLM features matter

**Decision point:** After Week 3 validation, decide if multi-LLM support is worth the complexity.

---

## Implementation Progress

### ✅ Week 2: Core Parser (COMPLETED)

**Status:** Markdown parser is working! Tests passing.

#### What's Built

**Markdown Parser** (`src/llang/parser/markdown.py`)
- ✅ Parses markdown-adjacent `.llang` syntax into canonical AST
- ✅ Handles all section types: `input`, `output`, `side_effects`, `requires`, `ensures`, `examples`, `documentation`
- ✅ Parses complex types with generics: `Result<T, E>`, `List<T>`, `Optional<T>`
- ✅ Parses type constraints: `Integer (min: 1, max: 100)`, `String (pattern: ^tok_)`
- ✅ Parses structured expressions for conditions
- ✅ Parses structured side effects with attributes
- ✅ Parses examples with expectations and tolerances
- ✅ Correctly distinguishes section headers from indented content

**Key Parser Features:**
- Flexible input parsing (handles various markdown styles)
- Canonical AST output (consistent structure)
- Proper indentation handling (fixed bug where example content overwrote type declarations)

#### Test Coverage

```bash
uv run pytest tests/test_parser.py -v
```

**Tests passing:**
- ✅ `test_parse_charge_card` - Complex real-world example
- ✅ `test_parse_simple_function` - Basic function spec

**Test files:**
- `tests/test_parser.py` - Parser test suite
- `examples/charge_card.llang` - Complete example specification

#### Example Usage

```python
from llang.parser.markdown import MarkdownParser

parser = MarkdownParser()
spec = parser.parse_file("examples/charge_card.llang")

# Access parsed AST
print(spec.name)  # "charge_credit_card"
print(spec.output_schema.name)  # "Result"
print(spec.output_schema.params[0].name)  # "PaymentConfirmation"
```

#### Architecture

```
charge_card.llang (markdown)
    ↓
MarkdownParser
    ↓
FunctionSpec (canonical AST)
    ├── Schema (input_schema)
    ├── Type (output_schema)
    ├── List[Effect] (side_effects)
    ├── List[Expr] (preconditions, postconditions)
    └── List[Example] (examples)
```

#### Critical Bug Fix

**Problem:** Parser was treating indented content as section headers.

Example that was breaking:
```markdown
examples:
  - input: {a: 1, b: 2}
    output: 3  # ← This was being parsed as "output:" section!
```

**Solution:** Check if line is indented before treating as section header.

```python
is_indented = line.startswith((' ', '\t'))

if not is_indented:
    # Only recognize section headers if not indented
    if stripped == 'output:':
        self.current_section = 'output'
```

This ensures example content doesn't overwrite type declarations.

### 🚧 Next Steps (Week 2 Remaining)

**Transpiler** (`src/llang/transpiler/python.py`)
- ⬜ Generate Python scaffolds from AST
- ⬜ Type-hinted function signatures
- ⬜ Precondition checks (assertions)
- ⬜ Function stubs with `NotImplementedError`
- ⬜ pytest test generation from examples

**Validator** (`src/llang/validator.py`)
- ⬜ Validate spec completeness
- ⬜ Type consistency checks
- ⬜ Example validation

**Once complete:** Full markdown → Python scaffold pipeline working!

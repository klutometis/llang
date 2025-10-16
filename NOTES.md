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

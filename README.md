# Lambda Lang

Language-agnostic specification format for function contracts.

## Quick Start

```bash
# Set up environment
uv sync

# Run tests
uv run python tests/test_ast.py

# Or with pytest (once we add it)
uv run pytest
```

## Structure

- `src/llang/` - Core library
  - `ast/` - AST node definitions
  - `parser/` - Parsers (markdown, JSON)
  - `transpiler/` - Code generators (Python, etc.)
- `tests/` - Test suite
- `examples/` - Example `.llang` specifications

## Status

Week 2 implementation in progress. See `SPEC.md` for full specification.

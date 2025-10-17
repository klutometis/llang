"""
Markdown Parser for Lambda Lang v0.1

Converts .llang markdown files into FunctionSpec AST objects.
Handles flexible input syntax while producing canonical AST output.
"""

import re
from typing import Optional, List, Dict, Any, Tuple
from pathlib import Path

from ..ast.nodes import (
    FunctionSpec, Schema, Type, Expr, Effect, Example
)


class MarkdownParser:
    """Parser for markdown-adjacent Lambda Lang syntax."""
    
    def __init__(self):
        self.spec_version = "0.1"
        self.reset()
    
    def reset(self):
        """Reset parser state."""
        self.function_name = None
        self.input_fields = {}
        self.output_type = None
        self.side_effects = []
        self.preconditions = []
        self.postconditions = []
        self.examples = []
        self.documentation = None
        self.metadata = {}
        
        self.current_section = None
        self.current_example = {}
        self.doc_lines = []
    
    def parse_file(self, filepath: str) -> FunctionSpec:
        """Parse a .llang file into a FunctionSpec."""
        with open(filepath, 'r') as f:
            content = f.read()
        return self.parse(content)
    
    def parse(self, content: str) -> FunctionSpec:
        """Parse Lambda Lang markdown content into FunctionSpec."""
        self.reset()
        lines = content.split('\n')
        
        i = 0
        while i < len(lines):
            line = lines[i]
            i = self._parse_line(line, lines, i)
        
        # Finalize last example if any
        if self.current_example and 'input' in self.current_example:
            self._finalize_current_example()
        
        # Finalize documentation if we were collecting it
        if self.doc_lines:
            self.documentation = '\n'.join(self.doc_lines).strip()
        
        # Build the FunctionSpec
        return FunctionSpec(
            spec_version=self.spec_version,
            name=self.function_name or "unnamed_function",
            input_schema=Schema(fields=self.input_fields),
            output_schema=self.output_type or Type(name="Unit"),
            side_effects=self.side_effects,
            preconditions=self.preconditions,
            postconditions=self.postconditions,
            examples=self.examples,
            documentation=self.documentation,
            metadata=self.metadata
        )
    
    def _parse_line(self, line: str, lines: List[str], index: int) -> int:
        """Parse a single line and return next index."""
        stripped = line.strip()
        
        # Skip empty lines and comments
        if not stripped or stripped.startswith('#'):
            return index + 1
        
        # Check if line is indented (part of current section content, not a header)
        is_indented = line.startswith((' ', '\t'))
        
        # Function declaration (only if not indented)
        if not is_indented and stripped.startswith('function '):
            self.function_name = stripped[9:].strip()
            self.current_section = None
            return index + 1
        
        # Section headers (only if not indented)
        if not is_indented:
            if stripped == 'input:':
                self.current_section = 'input'
                return index + 1
            
            if stripped == 'output:' or stripped.startswith('output:'):
                self.current_section = 'output'
                if ':' in stripped and len(stripped) > 7:
                    # inline: "output: Result<T, E>"
                    output_text = stripped.split(':', 1)[1].strip()
                    self.output_type = self._parse_type(output_text)
                return index + 1
            
            if stripped == 'side_effects:':
                self.current_section = 'side_effects'
                return index + 1
            
            if stripped == 'requires:':
                self.current_section = 'requires'
                return index + 1
            
            if stripped == 'ensures:':
                self.current_section = 'ensures'
                return index + 1
            
            if stripped == 'examples:':
                self.current_section = 'examples'
                return index + 1
            
            if stripped == 'documentation:' or stripped.startswith('documentation:'):
                self.current_section = 'documentation'
                if '|' in stripped:
                    # Multiline documentation starts next line
                    return index + 1
                return index + 1
        
        # Parse content based on current section
        if self.current_section == 'input':
            return self._parse_input_field(stripped, index)
        
        elif self.current_section == 'output':
            if not self.output_type:
                self.output_type = self._parse_type(stripped)
            return index + 1
        
        elif self.current_section == 'side_effects':
            return self._parse_side_effect(stripped, index)
        
        elif self.current_section == 'requires':
            return self._parse_precondition(stripped, index)
        
        elif self.current_section == 'ensures':
            return self._parse_postcondition(stripped, index)
        
        elif self.current_section == 'examples':
            return self._parse_example_line(stripped, lines, index)
        
        elif self.current_section == 'documentation':
            self.doc_lines.append(line.rstrip())
            return index + 1
        
        return index + 1
    
    def _parse_input_field(self, line: str, index: int) -> int:
        """Parse an input field declaration."""
        # Format: "field_name: Type (constraint: value)"
        if ':' not in line:
            return index + 1
        
        name, type_str = line.split(':', 1)
        name = name.strip()
        type_obj = self._parse_type(type_str.strip())
        
        self.input_fields[name] = type_obj
        return index + 1
    
    def _parse_type(self, type_str: str) -> Type:
        """Parse a type string into a Type object."""
        type_str = type_str.strip()
        
        # Extract constraints in parentheses
        constraints = None
        if '(' in type_str and ')' in type_str:
            main_part, constraint_part = type_str.split('(', 1)
            constraint_part = constraint_part.rstrip(')')
            type_str = main_part.strip()
            constraints = self._parse_constraints(constraint_part)
        
        # Handle Optional<T>
        optional = False
        if type_str.startswith('Optional<') and type_str.endswith('>'):
            optional = True
            type_str = type_str[9:-1].strip()
        
        # Handle generic types: List<T>, Result<T, E>
        params = None
        if '<' in type_str and '>' in type_str:
            base_name = type_str[:type_str.index('<')].strip()
            param_str = type_str[type_str.index('<')+1:type_str.rindex('>')].strip()
            
            # Split by comma but respect nested generics
            param_parts = self._split_generic_params(param_str)
            params = [self._parse_type(p.strip()) for p in param_parts]
            
            return Type(
                name=base_name,
                params=params,
                optional=optional,
                constraints=constraints
            )
        
        # Simple type
        return Type(
            name=type_str,
            optional=optional,
            constraints=constraints
        )
    
    def _split_generic_params(self, param_str: str) -> List[str]:
        """Split generic parameters by comma, respecting nested <>."""
        parts = []
        current = []
        depth = 0
        
        for char in param_str:
            if char == '<':
                depth += 1
                current.append(char)
            elif char == '>':
                depth -= 1
                current.append(char)
            elif char == ',' and depth == 0:
                parts.append(''.join(current))
                current = []
            else:
                current.append(char)
        
        if current:
            parts.append(''.join(current))
        
        return parts
    
    def _parse_constraints(self, constraint_str: str) -> Dict[str, Any]:
        """Parse constraint string into dictionary."""
        constraints = {}
        
        # Split by comma
        parts = [p.strip() for p in constraint_str.split(',')]
        
        for part in parts:
            if ':' in part:
                key, value = part.split(':', 1)
                key = key.strip()
                value = value.strip()
                
                # Try to parse as number
                try:
                    if '.' in value:
                        value = float(value)
                    else:
                        value = int(value)
                except ValueError:
                    # Keep as string, remove quotes if present
                    value = value.strip('"\'')
                
                constraints[key] = value
        
        return constraints
    
    def _parse_side_effect(self, line: str, index: int) -> int:
        """Parse a side effect declaration."""
        # Format: "- category.action target (attr: value)"
        line = line.lstrip('- ').strip()
        
        if not line:
            return index + 1
        
        # Extract attributes in parentheses
        attrs = None
        if '(' in line and ')' in line:
            main_part, attr_part = line.split('(', 1)
            attr_part = attr_part.rstrip(')')
            line = main_part.strip()
            attrs = self._parse_constraints(attr_part)
        
        # Parse category.action target
        parts = line.split()
        if '.' not in parts[0]:
            return index + 1
        
        category, action = parts[0].split('.', 1)
        target = ' '.join(parts[1:]) if len(parts) > 1 else None
        
        effect = Effect(
            category=category,
            action=action,
            target=target,
            attrs=attrs
        )
        self.side_effects.append(effect)
        
        return index + 1
    
    def _parse_precondition(self, line: str, index: int) -> int:
        """Parse a precondition (requires clause)."""
        line = line.lstrip('- ').strip()
        
        if not line:
            return index + 1
        
        expr = self._parse_expression(line)
        if expr:
            self.preconditions.append(expr)
        
        return index + 1
    
    def _parse_postcondition(self, line: str, index: int) -> int:
        """Parse a postcondition (ensures clause)."""
        line = line.lstrip('- ').strip()
        
        if not line:
            return index + 1
        
        # For now, treat postconditions as simple expressions
        # TODO: Handle "on Ok:" and "on Err:" patterns
        expr = self._parse_expression(line)
        if expr:
            self.postconditions.append(expr)
        
        return index + 1
    
    def _parse_expression(self, expr_str: str) -> Optional[Expr]:
        """Parse an expression string into Expr AST."""
        expr_str = expr_str.strip()
        
        # Handle "matches" operator specially
        if ' matches ' in expr_str:
            parts = expr_str.split(' matches ', 1)
            var_name = parts[0].strip()
            pattern = parts[1].strip().strip('/')
            
            return Expr(
                kind="call",
                func="matches",
                args=[
                    Expr(kind="var", name=var_name),
                    Expr(kind="const", value=pattern)
                ]
            )
        
        # Handle comparison operators
        for op in ['<=', '>=', '==', '!=', '<', '>']:
            if f' {op} ' in expr_str:
                parts = expr_str.split(f' {op} ', 1)
                left = self._parse_simple_expr(parts[0].strip())
                right = self._parse_simple_expr(parts[1].strip())
                
                return Expr(
                    kind="compare",
                    op=op,
                    left=left,
                    right=right
                )
        
        # Handle logical operators
        if ' and ' in expr_str:
            parts = expr_str.split(' and ', 1)
            left = self._parse_expression(parts[0].strip())
            right = self._parse_expression(parts[1].strip())
            return Expr(kind="and", left=left, right=right)
        
        if ' or ' in expr_str:
            parts = expr_str.split(' or ', 1)
            left = self._parse_expression(parts[0].strip())
            right = self._parse_expression(parts[1].strip())
            return Expr(kind="or", left=left, right=right)
        
        # Simple expression (variable or constant)
        return self._parse_simple_expr(expr_str)
    
    def _parse_simple_expr(self, expr_str: str) -> Expr:
        """Parse a simple expression (variable or constant)."""
        expr_str = expr_str.strip()
        
        # Try to parse as number
        try:
            if '.' in expr_str:
                return Expr(kind="const", value=float(expr_str))
            else:
                return Expr(kind="const", value=int(expr_str))
        except ValueError:
            pass
        
        # Boolean constants
        if expr_str.lower() in ('true', 'false'):
            return Expr(kind="const", value=expr_str.lower() == 'true')
        
        # String literal
        if (expr_str.startswith('"') and expr_str.endswith('"')) or \
           (expr_str.startswith("'") and expr_str.endswith("'")):
            return Expr(kind="const", value=expr_str[1:-1])
        
        # Otherwise it's a variable
        return Expr(kind="var", name=expr_str)
    
    def _parse_example_line(self, line: str, lines: List[str], index: int) -> int:
        """Parse an example line."""
        # Examples start with "- " or are continuations
        if line.startswith('- '):
            # Finalize previous example if any
            if self.current_example and 'input' in self.current_example:
                self._finalize_current_example()
            
            # Start new example
            self.current_example = {}
            line = line[2:].strip()
        
        # Parse example fields
        if line.startswith('input:'):
            input_str = line[6:].strip()
            self.current_example['input'] = self._parse_dict(input_str)
        
        elif line.startswith('output:'):
            output_str = line[7:].strip()
            self.current_example['output'] = self._parse_value(output_str)
        
        elif line.startswith('expect:'):
            expect_str = line[7:].strip()
            self.current_example['expectation'] = self._parse_expectation(expect_str)
        
        elif line.startswith('compare:'):
            compare_str = line[8:].strip()
            self.current_example['compare'] = compare_str
        
        elif line.startswith('tolerance:'):
            tolerance_str = line[10:].strip()
            self.current_example['tolerance'] = float(tolerance_str)
        
        return index + 1
    
    def _finalize_current_example(self):
        """Convert current_example dict into Example object."""
        if 'input' not in self.current_example:
            return
        
        example = Example(
            input=self.current_example.get('input', {}),
            output=self.current_example.get('output'),
            expectation=self.current_example.get('expectation', {"type": "Ok"}),
            compare=self.current_example.get('compare', 'exact'),
            tolerance=self.current_example.get('tolerance')
        )
        self.examples.append(example)
        self.current_example = {}
    
    def _parse_dict(self, dict_str: str) -> Dict[str, Any]:
        """Parse a dictionary string like {key: value, ...}."""
        dict_str = dict_str.strip()
        
        if not dict_str.startswith('{') or not dict_str.endswith('}'):
            return {}
        
        dict_str = dict_str[1:-1]  # Remove braces
        
        result = {}
        parts = self._split_dict_items(dict_str)
        
        for part in parts:
            if ':' not in part:
                continue
            
            key, value = part.split(':', 1)
            key = key.strip().strip('"\'')
            value = value.strip()
            
            result[key] = self._parse_value(value)
        
        return result
    
    def _split_dict_items(self, dict_str: str) -> List[str]:
        """Split dictionary items by comma, respecting nested structures."""
        items = []
        current = []
        depth = 0
        in_string = False
        string_char = None
        
        for char in dict_str:
            if char in ('"', "'") and not in_string:
                in_string = True
                string_char = char
                current.append(char)
            elif char == string_char and in_string:
                in_string = False
                string_char = None
                current.append(char)
            elif char in ('{', '[') and not in_string:
                depth += 1
                current.append(char)
            elif char in ('}', ']') and not in_string:
                depth -= 1
                current.append(char)
            elif char == ',' and depth == 0 and not in_string:
                items.append(''.join(current))
                current = []
            else:
                current.append(char)
        
        if current:
            items.append(''.join(current))
        
        return items
    
    def _parse_value(self, value_str: str) -> Any:
        """Parse a value string into appropriate Python type."""
        value_str = value_str.strip()
        
        # null
        if value_str == 'null':
            return None
        
        # Boolean
        if value_str.lower() in ('true', 'false'):
            return value_str.lower() == 'true'
        
        # Number
        try:
            if '.' in value_str:
                return float(value_str)
            else:
                return int(value_str)
        except ValueError:
            pass
        
        # String (remove quotes)
        if (value_str.startswith('"') and value_str.endswith('"')) or \
           (value_str.startswith("'") and value_str.endswith("'")):
            return value_str[1:-1]
        
        # Dictionary
        if value_str.startswith('{') and value_str.endswith('}'):
            return self._parse_dict(value_str)
        
        # List (TODO if needed)
        
        # Default: return as string
        return value_str
    
    def _parse_expectation(self, expect_str: str) -> Dict[str, Any]:
        """Parse expectation string like 'Ok' or 'Err(InvalidAmount)'."""
        expect_str = expect_str.strip()
        
        if expect_str == 'Ok':
            return {"type": "Ok"}
        
        if expect_str.startswith('Err'):
            if '(' in expect_str and ')' in expect_str:
                variant = expect_str[expect_str.index('(')+1:expect_str.index(')')]
                return {"type": "Err", "variant": variant}
            return {"type": "Err"}
        
        return {"type": expect_str}

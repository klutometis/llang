# Lambda Lang State Machines Specification

**Version:** 0.2.0-experimental  
**Status:** Draft - Active Development  
**Last Updated:** 2025-10-17

## Vision Statement

**State Machines** provide a formal specification for **pure state transitions**. They enable:

1. **Predictable state management** - Every transition is explicit and traceable
2. **Compile-time validation** - Invalid transitions caught at spec time
3. **Visual representation** - State diagrams generated automatically
4. **Type-safe state** - State variables are typed and validated

**Core hypothesis:** Explicit state machines prevent state-related bugs by making all transitions visible and verifiable before implementation.

State machines are **synchronous, pure, and deterministic**:
- No side effects (no database, HTTP, file I/O)
- No async operations
- Given current state + event → new state is always the same

---

## Design Principles

### 1. Simplicity Over Power
State machines should be as simple as possible. Complex orchestration belongs in workflows.

### 2. Pure Transitions
State transitions are pure functions: `(current_state, event, data) → new_state`

### 3. Explicit States
All states must be declared upfront. No implicit or hidden states.

### 4. Guarded Transitions
Transitions can have guards (conditions) that determine if they're allowed.

### 5. Embedded or Standalone
State machines can exist independently or be embedded in workflows.

---

## When to Use State Machines vs Workflows

| Use State Machine | Use Workflow |
|-------------------|--------------|
| UI component state | Multi-step user process |
| Form validation | API integration |
| Navigation state | File upload → process → display |
| Game state | Payment flow |
| Toggle features | Data pipeline |
| Pure state logic | Side effects required |

**Rule of thumb:** If it needs to call external services or wait for async operations, use a workflow. If it's pure state transitions, use a state machine.

**State machines can be embedded in workflows:**
```llang
workflow CheckoutProcess:
  state_machine: CartStateMachine
  # Workflow adds side effects (payment API, database) on top of state transitions
```

---

## Syntax: Markdown-Adjacent

### Complete Example: Modal Dialog State Machine

```llang
statemachine ModalDialog

description: |
  Manages the state of a modal dialog with transitions between closed, 
  opening (animation), open, and closing (animation) states.

states:
  closed:
    initial: true
    data: {}
    
  opening:
    data:
      animation_progress: Float (min: 0.0, max: 1.0)
    
  open:
    data:
      content: String
      can_dismiss: Boolean
    
  closing:
    data:
      animation_progress: Float (min: 0.0, max: 1.0)

events:
  show:
    data:
      content: String
      dismissable: Boolean = true
  
  animation_tick:
    data:
      progress: Float
  
  dismiss:
    data: {}
  
  force_close:
    data: {}

transitions:

  from closed:
    on show:
      guard: content.length > 0
      to: opening
      action: |
        Set animation_progress = 0.0
        Set content = event.content
        Set can_dismiss = event.dismissable
      
  from opening:
    on animation_tick:
      guard: animation_progress < 1.0
      to: opening
      action: |
        Set animation_progress = event.progress
    
    on animation_tick:
      guard: animation_progress >= 1.0
      to: open
      action: |
        Set animation_progress = 1.0
  
  from open:
    on dismiss:
      guard: can_dismiss == true
      to: closing
      action: |
        Set animation_progress = 1.0
    
    on force_close:
      to: closed
      action: |
        Clear all state
  
  from closing:
    on animation_tick:
      guard: animation_progress > 0.0
      to: closing
      action: |
        Set animation_progress = event.progress
    
    on animation_tick:
      guard: animation_progress <= 0.0
      to: closed
      action: |
        Clear all state

invariants:
  - animation_progress >= 0.0 and animation_progress <= 1.0
  - in state opening or closing: animation_progress is set
  - in state open: content.length > 0

examples:
  - name: "show and dismiss modal"
    initial_state: closed
    events:
      - show: {content: "Hello World", dismissable: true}
      - animation_tick: {progress: 0.5}
      - animation_tick: {progress: 1.0}
      - dismiss: {}
      - animation_tick: {progress: 0.5}
      - animation_tick: {progress: 0.0}
    expected_final_state: closed
    expected_transitions: [closed→opening, opening→opening, opening→open, open→closing, closing→closing, closing→closed]
  
  - name: "cannot dismiss if not dismissable"
    initial_state: open
    state_data: {content: "Important", can_dismiss: false}
    events:
      - dismiss: {}
    expected_final_state: open
    expected_error: "Guard failed: can_dismiss == true"
  
  - name: "force close works regardless"
    initial_state: open
    state_data: {content: "Important", can_dismiss: false}
    events:
      - force_close: {}
    expected_final_state: closed
```

---

## Complete Example: Form Wizard State Machine

```llang
statemachine FormWizard

description: |
  Multi-step form with validation at each step. Only proceeds to next 
  step if current step is valid.

states:
  step1_personal_info:
    initial: true
    data:
      name: Optional<String>
      email: Optional<String>
      is_valid: Boolean = false
  
  step2_address:
    data:
      street: Optional<String>
      city: Optional<String>
      zip: Optional<String>
      is_valid: Boolean = false
  
  step3_payment:
    data:
      card_number: Optional<String>
      expiry: Optional<String>
      is_valid: Boolean = false
  
  review:
    data:
      all_data: Map<String, String>
  
  submitted:
    terminal: true
    data:
      confirmation_id: String

events:
  update_field:
    data:
      field: String
      value: String
  
  next:
    data: {}
  
  back:
    data: {}
  
  submit:
    data: {}

transitions:

  from step1_personal_info:
    on update_field:
      to: step1_personal_info
      action: |
        Update field with value
        Validate: name.length > 0 and email matches /^.+@.+\..+$/
        Set is_valid = validation result
    
    on next:
      guard: is_valid == true
      to: step2_address
      action: |
        Carry forward: name, email
  
  from step2_address:
    on update_field:
      to: step2_address
      action: |
        Update field with value
        Validate: street.length > 0 and city.length > 0 and zip matches /^\d{5}$/
        Set is_valid = validation result
    
    on next:
      guard: is_valid == true
      to: step3_payment
      action: |
        Carry forward: street, city, zip
    
    on back:
      to: step1_personal_info
      action: |
        Restore previous data
  
  from step3_payment:
    on update_field:
      to: step3_payment
      action: |
        Update field with value
        Validate: card_number.length == 16 and expiry matches /^\d{2}\/\d{2}$/
        Set is_valid = validation result
    
    on next:
      guard: is_valid == true
      to: review
      action: |
        Collect all_data from all steps
    
    on back:
      to: step2_address
      action: |
        Restore previous data
  
  from review:
    on submit:
      to: submitted
      action: |
        Generate confirmation_id = random_uuid()
    
    on back:
      to: step3_payment
      action: |
        Restore previous data

invariants:
  - Only step1_personal_info can be initial state
  - Cannot reach review without passing through all previous steps with is_valid=true
  - submitted is terminal (no transitions out)
  - all_data in review contains fields from all steps

examples:
  - name: "complete happy path"
    initial_state: step1_personal_info
    events:
      - update_field: {field: "name", value: "Alice"}
      - update_field: {field: "email", value: "alice@example.com"}
      - next: {}
      - update_field: {field: "street", value: "123 Main St"}
      - update_field: {field: "city", value: "Portland"}
      - update_field: {field: "zip", value: "97201"}
      - next: {}
      - update_field: {field: "card_number", value: "1234567812345678"}
      - update_field: {field: "expiry", value: "12/25"}
      - next: {}
      - submit: {}
    expected_final_state: submitted
    assert: confirmation_id is set
  
  - name: "cannot skip steps"
    initial_state: step1_personal_info
    events:
      - next: {}  # Without filling in data
    expected_final_state: step1_personal_info
    expected_error: "Guard failed: is_valid == true"
  
  - name: "back navigation works"
    initial_state: step2_address
    events:
      - back: {}
    expected_final_state: step1_personal_info
```

---

## Complete Example: Game State Machine

```llang
statemachine GameState

description: |
  Simple game state with menu, playing, paused, game over states.

states:
  main_menu:
    initial: true
    data: {}
  
  playing:
    data:
      score: Integer (min: 0)
      level: Integer (min: 1)
      lives: Integer (min: 0, max: 3)
      is_paused: Boolean = false
  
  paused:
    data:
      score: Integer
      level: Integer
      lives: Integer
  
  game_over:
    terminal: true
    data:
      final_score: Integer
      high_score_beaten: Boolean

events:
  start_game:
    data: {}
  
  score_point:
    data:
      points: Integer (min: 1)
  
  lose_life:
    data: {}
  
  level_up:
    data: {}
  
  pause:
    data: {}
  
  resume:
    data: {}
  
  quit_to_menu:
    data: {}

transitions:

  from main_menu:
    on start_game:
      to: playing
      action: |
        Set score = 0
        Set level = 1
        Set lives = 3
        Set is_paused = false
  
  from playing:
    on score_point:
      to: playing
      action: |
        Set score = score + event.points
    
    on lose_life:
      guard: lives > 1
      to: playing
      action: |
        Set lives = lives - 1
    
    on lose_life:
      guard: lives == 1
      to: game_over
      action: |
        Set final_score = score
        Set high_score_beaten = (score > get_high_score())
    
    on level_up:
      to: playing
      action: |
        Set level = level + 1
    
    on pause:
      to: paused
      action: |
        Carry forward: score, level, lives
  
  from paused:
    on resume:
      to: playing
      action: |
        Restore: score, level, lives
        Set is_paused = false
    
    on quit_to_menu:
      to: main_menu
      action: |
        Clear all state
  
  from game_over:
    on quit_to_menu:
      to: main_menu
      action: |
        Clear all state

invariants:
  - lives in playing state: 1 <= lives <= 3
  - score is always non-negative
  - level is always >= 1
  - game_over is only reachable from playing with lives == 1

examples:
  - name: "play until game over"
    initial_state: main_menu
    events:
      - start_game: {}
      - score_point: {points: 10}
      - score_point: {points: 5}
      - lose_life: {}
      - lose_life: {}
      - lose_life: {}  # Last life
    expected_final_state: game_over
    assert: final_score == 15
  
  - name: "pause and resume"
    initial_state: playing
    state_data: {score: 100, level: 2, lives: 3}
    events:
      - pause: {}
      - resume: {}
    expected_final_state: playing
    assert: score == 100 and level == 2 and lives == 3
```

---

## Canonical AST (Internal Representation)

```python
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Literal
from enum import Enum

@dataclass
class StateData:
    """Data associated with a state."""
    name: str
    type: Type  # From SPEC.md Type system
    default_value: Optional[Any] = None

@dataclass
class State:
    """A single state in the state machine."""
    name: str
    data_fields: List[StateData]
    is_initial: bool = False
    is_terminal: bool = False
    
@dataclass
class Event:
    """An event that triggers transitions."""
    name: str
    data_fields: List[StateData]

@dataclass
class Guard:
    """Condition that must be true for transition to occur."""
    condition: Expr  # From SPEC.md Expr system
    error_message: Optional[str] = None

@dataclass
class Transition:
    """State transition triggered by an event."""
    from_state: str
    event: str
    to_state: str
    guard: Optional[Guard] = None
    actions: List[str] = field(default_factory=list)  # State updates
    description: Optional[str] = None

@dataclass
class StateMachineExample:
    """Example execution trace for testing."""
    name: str
    initial_state: str
    initial_data: Optional[Dict[str, Any]] = None
    events: List[Dict[str, Any]] = field(default_factory=list)
    expected_final_state: str
    expected_transitions: Optional[List[str]] = None
    expected_error: Optional[str] = None
    assertions: List[str] = field(default_factory=list)

@dataclass
class StateMachineSpec:
    """The complete state machine specification."""
    spec_version: str  # "0.2"
    name: str
    description: str
    states: List[State]
    events: List[Event]
    transitions: List[Transition]
    invariants: List[Expr]
    examples: List[StateMachineExample]
    metadata: Dict[str, Any] = field(default_factory=dict)
```

---

## Transpilation Strategy

### Target: Python (Enum-based Implementation)

**Input:** State machine spec (markdown or JSON)

**Output:**
1. State enum
2. Event dataclasses
3. State machine class with transition methods
4. Type-safe state data
5. pytest test suite from examples

**Example Output:**

```python
from enum import Enum
from dataclasses import dataclass
from typing import Optional, Dict, Any, Callable

class State(Enum):
    """Generated states for ModalDialog"""
    CLOSED = "closed"
    OPENING = "opening"
    OPEN = "open"
    CLOSING = "closing"

@dataclass
class ShowEvent:
    content: str
    dismissable: bool = True

@dataclass
class AnimationTickEvent:
    progress: float

@dataclass
class DismissEvent:
    pass

@dataclass
class ForceCloseEvent:
    pass

@dataclass
class StateData:
    """Current state data"""
    # Fields vary by state
    animation_progress: Optional[float] = None
    content: Optional[str] = None
    can_dismiss: Optional[bool] = None

class ModalDialogStateMachine:
    """Generated from state machine spec: ModalDialog"""
    
    def __init__(self):
        self.current_state: State = State.CLOSED
        self.data: StateData = StateData()
        self.transition_history: List[str] = []
        
        # Callbacks
        self.on_transition: Optional[Callable[[State, State], None]] = None
        self.on_error: Optional[Callable[[str], None]] = None
    
    def handle_show(self, event: ShowEvent) -> bool:
        """Handle show event"""
        if self.current_state != State.CLOSED:
            return False
        
        # Guard
        if len(event.content) == 0:
            self._handle_error("Guard failed: content.length > 0")
            return False
        
        # Transition
        old_state = self.current_state
        self.current_state = State.OPENING
        
        # Actions
        self.data.animation_progress = 0.0
        self.data.content = event.content
        self.data.can_dismiss = event.dismissable
        
        # Record transition
        self._record_transition(old_state, self.current_state, "show")
        
        return True
    
    def handle_animation_tick(self, event: AnimationTickEvent) -> bool:
        """Handle animation_tick event"""
        
        # From OPENING state
        if self.current_state == State.OPENING:
            # Guard: animation_progress < 1.0
            if self.data.animation_progress < 1.0:
                # Stay in OPENING
                self.data.animation_progress = event.progress
                self._record_transition(State.OPENING, State.OPENING, "animation_tick")
                return True
            
            # Guard: animation_progress >= 1.0
            if self.data.animation_progress >= 1.0:
                # Transition to OPEN
                old_state = self.current_state
                self.current_state = State.OPEN
                self.data.animation_progress = 1.0
                self._record_transition(old_state, State.OPEN, "animation_tick")
                return True
        
        # From CLOSING state
        if self.current_state == State.CLOSING:
            # Guard: animation_progress > 0.0
            if self.data.animation_progress > 0.0:
                # Stay in CLOSING
                self.data.animation_progress = event.progress
                self._record_transition(State.CLOSING, State.CLOSING, "animation_tick")
                return True
            
            # Guard: animation_progress <= 0.0
            if self.data.animation_progress <= 0.0:
                # Transition to CLOSED
                old_state = self.current_state
                self.current_state = State.CLOSED
                self._clear_data()
                self._record_transition(old_state, State.CLOSED, "animation_tick")
                return True
        
        return False
    
    def handle_dismiss(self, event: DismissEvent) -> bool:
        """Handle dismiss event"""
        if self.current_state != State.OPEN:
            return False
        
        # Guard
        if not self.data.can_dismiss:
            self._handle_error("Guard failed: can_dismiss == true")
            return False
        
        # Transition
        old_state = self.current_state
        self.current_state = State.CLOSING
        self.data.animation_progress = 1.0
        
        self._record_transition(old_state, State.CLOSING, "dismiss")
        return True
    
    def handle_force_close(self, event: ForceCloseEvent) -> bool:
        """Handle force_close event"""
        if self.current_state != State.OPEN:
            return False
        
        # Transition
        old_state = self.current_state
        self.current_state = State.CLOSED
        self._clear_data()
        
        self._record_transition(old_state, State.CLOSED, "force_close")
        return True
    
    def _clear_data(self):
        """Clear all state data"""
        self.data = StateData()
    
    def _record_transition(self, from_state: State, to_state: State, event: str):
        """Record transition for debugging/testing"""
        transition = f"{from_state.value}→{to_state.value}"
        self.transition_history.append(transition)
        
        if self.on_transition:
            self.on_transition(from_state, to_state)
    
    def _handle_error(self, message: str):
        """Handle transition errors"""
        if self.on_error:
            self.on_error(message)
    
    def get_state(self) -> State:
        """Get current state"""
        return self.current_state
    
    def get_data(self) -> StateData:
        """Get current state data"""
        return self.data
    
    def get_transition_history(self) -> List[str]:
        """Get list of transitions"""
        return self.transition_history.copy()
```

**Generated Tests:**

```python
import pytest
from statemachine import ModalDialogStateMachine, State, ShowEvent, AnimationTickEvent, DismissEvent

def test_show_and_dismiss_modal():
    """Example: show and dismiss modal"""
    sm = ModalDialogStateMachine()
    
    assert sm.get_state() == State.CLOSED
    
    # Show modal
    assert sm.handle_show(ShowEvent(content="Hello World", dismissable=True))
    assert sm.get_state() == State.OPENING
    
    # Animate opening
    assert sm.handle_animation_tick(AnimationTickEvent(progress=0.5))
    assert sm.get_state() == State.OPENING
    
    assert sm.handle_animation_tick(AnimationTickEvent(progress=1.0))
    assert sm.get_state() == State.OPEN
    
    # Dismiss
    assert sm.handle_dismiss(DismissEvent())
    assert sm.get_state() == State.CLOSING
    
    # Animate closing
    assert sm.handle_animation_tick(AnimationTickEvent(progress=0.5))
    assert sm.get_state() == State.CLOSING
    
    assert sm.handle_animation_tick(AnimationTickEvent(progress=0.0))
    assert sm.get_state() == State.CLOSED
    
    # Verify transition history
    expected = ["closed→opening", "opening→opening", "opening→open", 
                "open→closing", "closing→closing", "closing→closed"]
    assert sm.get_transition_history() == expected

def test_cannot_dismiss_if_not_dismissable():
    """Example: cannot dismiss if not dismissable"""
    sm = ModalDialogStateMachine()
    
    # Manually set to open state with can_dismiss=False
    sm.current_state = State.OPEN
    sm.data.content = "Important"
    sm.data.can_dismiss = False
    
    # Try to dismiss
    errors = []
    sm.on_error = lambda msg: errors.append(msg)
    
    assert not sm.handle_dismiss(DismissEvent())
    assert sm.get_state() == State.OPEN
    assert len(errors) == 1
    assert "Guard failed: can_dismiss == true" in errors[0]

def test_force_close_works_regardless():
    """Example: force close works regardless"""
    sm = ModalDialogStateMachine()
    
    # Manually set to open state with can_dismiss=False
    sm.current_state = State.OPEN
    sm.data.content = "Important"
    sm.data.can_dismiss = False
    
    # Force close
    assert sm.handle_force_close(ForceCloseEvent())
    assert sm.get_state() == State.CLOSED
```

---

## Relationship to Workflows

State machines are **embedded** in workflows:

```llang
workflow ImageEditor:
  state_machine: UIStateMachine
  
  # Workflow adds side effects on state transitions
  on state_transition:
    from: idle
    to: processing
    side_effect: |
      Call detect_text_areas(image)  # HTTP call
      Save to database
```

**Key differences:**

| State Machine | Workflow |
|--------------|----------|
| Pure state transitions | State transitions + side effects |
| Synchronous | Async operations |
| No external calls | HTTP, database, file I/O |
| Deterministic | May depend on external state |
| Fast | May have latency |

---

## Visual Representation

State machines can be automatically visualized:

```
┌─────────────┐  show   ┌──────────┐  animation_tick  ┌──────┐
│   CLOSED    │────────>│  OPENING │─────────────────>│ OPEN │
│  (initial)  │         └──────────┘   (progress=1.0) └──────┘
└─────────────┘              │                            │
      ▲                      │                            │ dismiss
      │                      │                            │
      │                      │ animation_tick             ▼
      │                      │ (progress<1.0)             ┌──────────┐
      │                      └────────────────────────────>│  OPENING │
      │ animation_tick                                     └──────────┘
      │ (progress=0.0)                                          │
      │                                                         │
      └─────────────────────────────────────────────────────────┘
```

**Tools:**
- `llang visualize modal.statemachine.llang` → Generates Mermaid diagram
- `llang visualize modal.statemachine.llang --format=dot` → Graphviz .dot file

---

## Validation Rules

### 1. States
- ✅ Exactly one initial state
- ✅ All states must be reachable from initial state
- ✅ Terminal states have no outgoing transitions
- ✅ State names are unique

### 2. Events
- ✅ Event names are unique
- ✅ All referenced events are declared

### 3. Transitions
- ✅ All `from_state` and `to_state` reference valid states
- ✅ All `event` references valid events
- ✅ Guards use only data available in current state
- ✅ No conflicting guards (two transitions from same state+event with overlapping guards)

### 4. Data
- ✅ State data fields have valid types
- ✅ Actions only reference fields that exist
- ✅ Type constraints are enforceable

### 5. Examples
- ✅ Initial state is valid
- ✅ All events in sequence are valid
- ✅ Expected final state is reachable
- ✅ Assertions reference valid data fields

---

## Composition Patterns

### 1. Hierarchical State Machines (v0.3)

```llang
statemachine Editor:
  state editing:
    substates:
      - text_editing
      - image_editing
      - table_editing
```

**Current stance:** Defer to v0.3. Keep flat state machines for now.

### 2. Parallel State Machines (v0.3)

```llang
statemachine UI:
  parallel:
    - ModalStateMachine
    - TooltipStateMachine
    - NotificationStateMachine
```

**Current stance:** Defer to v0.3. Use independent state machines instead.

### 3. State Machine References (v0.2)

```llang
workflow CheckoutProcess:
  state_machines:
    - cart: CartStateMachine
    - payment: PaymentStateMachine
  
  # Workflow coordinates between them
```

**Current stance:** Support in v0.2. Workflows can embed multiple state machines.

---

## Open Questions (To Resolve in v0.2)

### 1. History States
Should state machines remember previous state?

```llang
state paused:
  history: true  # Remembers which state we came from
  
on resume:
  to: (history)  # Return to previous state
```

**Current stance:** Include in v0.2. Useful for pause/resume patterns.

### 2. Entry/Exit Actions
Should states have actions when entering/exiting?

```llang
state loading:
  on_entry: show_spinner()
  on_exit: hide_spinner()
```

**Current stance:** Include in v0.2. Common pattern, easy to implement.

### 3. Wildcard Transitions
Should we support "from any state" transitions?

```llang
from *:
  on error:
    to: error_state
```

**Current stance:** Include in v0.2. Error handling is common use case.

---

## Success Metrics (8-Week Checkpoint)

**Quantitative:**
- ✅ 10+ state machine specs written and parsed
- ✅ Generated code is maintainable and type-safe
- ✅ Tests from examples pass
- ✅ State machines successfully embedded in workflows

**Qualitative:**
- ✅ State machines clarify UI component state
- ✅ Easier to reason about state transitions
- ✅ Visual diagrams are accurate and helpful
- ✅ Integration with workflows is seamless

**Key Question:** Do state machine specs prevent state-related bugs compared to ad-hoc state management?

---

## Immediate Next Steps

**This week:**
1. ✅ Finalize STATEMACHINES.md (this document)
2. ⬜ Implement StateMachineSpec AST in Python
3. ⬜ Write markdown → StateMachineSpec parser
4. ⬜ Hand-write 5 example state machines

**Next 2 weeks:**
5. ⬜ Implement Python state machine transpiler
6. ⬜ Add state machine visualization (Mermaid)
7. ⬜ Test embedding state machines in workflows
8. ⬜ Validate with real UI components

---

## Appendix: Comparison to Existing State Machine Libraries

| Library | Language | How StateMachines.md Differs |
|---------|----------|------------------------------|
| **XState** | JavaScript | Code-level, not spec-level |
| **Statecharts** | Visual | Visual-first, not text-first |
| **Spring State Machine** | Java | Java-specific, complex |
| **robot** | JavaScript | Minimal, but no spec format |
| **Redux** | JavaScript | Not explicitly state machines |

**Lambda Lang State Machines** provide:
- **Language-agnostic specs** - One spec → multiple languages
- **Compile-time validation** - Catch errors before running
- **Visual generation** - Diagrams from specs
- **Test generation** - Tests from examples
- **Workflow integration** - Seamless composition

---

## Document Status

**Version:** 0.2.0-experimental  
**Status:** Draft - Active Development  
**Depends On:** SPEC.md v0.1 (type system, expressions)  
**Complements:** WORKFLOWS.md v0.2 (workflows embed state machines)  
**Next Review:** After 5 state machine specs validated

---

*This specification extends Lambda Lang to pure state management while maintaining the core philosophy: structured thinking produces better code.*

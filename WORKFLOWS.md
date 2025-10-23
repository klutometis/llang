# Lambda Lang Workflows Specification

**Version:** 0.2.0-experimental  
**Status:** Draft - Active Development  
**Last Updated:** 2025-10-17

## Vision Statement

**Workflows** extend Lambda Lang from individual functions to **multi-step orchestration**. They enable specification of:

1. **Sequential processes** - Steps that execute in order with state transitions
2. **User interactions** - Points where user input drives the flow
3. **Error recovery** - What happens when steps fail
4. **State management** - How data flows between steps

**Core hypothesis:** Just as function specs force clearer thinking about inputs/outputs, workflow specs force clearer thinking about **process orchestration** before implementation.

---

## Design Principles

### 1. Workflows Compose Functions
Workflows reference function specs from `SPEC.md`. They describe **HOW** functions connect, not what functions do.

### 2. State is Explicit
All state variables must be declared upfront. No hidden state.

### 3. Transitions are Clear
Every step declares what happens on success, failure, and user actions.

### 4. UI is Separated from Logic
Workflows declare **what UI is needed**, not how it's styled. Rendering is implementation detail.

### 5. Testable Flows
Each step should be testable independently. Workflows generate integration tests.

---

## When to Use Workflows vs Functions

| Use Function Spec | Use Workflow Spec |
|-------------------|-------------------|
| Pure computation | Multi-step process |
| Single responsibility | Orchestration |
| Stateless | Stateful |
| One-shot execution | Long-running interaction |
| Example: `calculate_tax(amount, rate)` | Example: `checkout_process` |

**Rule of thumb:** If it has more than one "then..." in the description, it's probably a workflow.

---

## Syntax: Markdown-Adjacent

### Complete Example: Image Text Regeneration Workflow

```llang
workflow ImageTextRegenerationApp

description: |
  Orchestrates the complete workflow from image upload to regenerated output.
  Users upload an image, select detected text areas, provide prompts, and 
  download the regenerated result.

state:
  current_image: Optional<Image>
  detected_boxes: List<BoundingBox>
  selected_box: Optional<BoundingBox>
  user_prompt: Optional<String>
  final_image: Optional<Image>
  status: Enum<Idle, Detecting, WaitingForSelection, Regenerating, Complete, Error>
  error_message: Optional<String>

steps:

  step upload_image:
    trigger: user uploads file
    input: 
      file: File
    
    validation:
      - file.size <= 10_000_000  # 10MB max
      - file.type in ["image/png", "image/jpeg", "image/webp"]
    
    action: |
      Load image from file into memory buffer.
      Set current_image = loaded image.
      Set status = Detecting.
    
    ui:
      - show file upload dialog
      - accept: .png, .jpg, .jpeg, .webp
      - max_size: 10MB
    
    on_success: goto detect_text_areas
    on_validation_error: 
      - show error dialog: "Invalid file. Must be PNG/JPEG/WebP under 10MB."
      - stay in Idle
    on_error:
      - show error dialog: "Failed to load image. Please try again."
      - stay in Idle

  step detect_text_areas:
    trigger: automatic after upload_image
    input:
      image: current_image
    
    action: |
      Call detect_text_areas(image, YOLO_ENDPOINT, confidence_threshold=0.7)
      Set detected_boxes = result
      Set status = WaitingForSelection
    
    functions:
      - detect_text_areas from SPEC.md  # References external function spec
    
    ui:
      - show progress spinner: "Detecting text areas..."
      - allow cancel button
    
    timeout: 30 seconds
    
    on_success: goto await_user_selection
    on_error:
      - set error_message = "Text detection failed. Please try a different image."
      - set status = Error
      - goto error_state
    on_timeout:
      - set error_message = "Detection is taking too long. Please try again."
      - set status = Error
      - goto error_state
    on_cancel:
      - set status = Idle
      - clear current_image
      - goto upload_image

  step await_user_selection:
    trigger: automatic after detect_text_areas
    input:
      boxes: detected_boxes
      image: current_image
    
    ui:
      - display current_image with detected_boxes overlaid as green rectangles
      - each box shows confidence score
      - on hover: highlight box in yellow
      - on click: select box, highlight in red
    
    interaction:
      user clicks on box:
        - find box where click_coordinates inside box.bounds
        - set selected_box = clicked_box
        - goto prompt_for_regeneration
      
      user clicks "Try Different Image":
        - clear all state
        - goto upload_image
    
    validation:
      - detected_boxes.length > 0
    
    on_no_boxes_detected:
      - show message: "No text detected. Try a different image or adjust settings."
      - offer "Upload Different Image" button
      - stay in await_user_selection

  step prompt_for_regeneration:
    trigger: user selects box in await_user_selection
    input:
      box: selected_box
    
    ui:
      - show dialog: "What text should appear in this area?"
      - text input field (multiline)
      - preview: show selected_box highlighted on image
      - buttons: [Submit, Back, Cancel]
    
    validation:
      - user_prompt.length >= 1
      - user_prompt.length <= 500
    
    interaction:
      user clicks Submit:
        - validate prompt
        - if valid: goto regenerate_area
        - if invalid: show inline error, stay in prompt_for_regeneration
      
      user clicks Back:
        - clear selected_box
        - goto await_user_selection
      
      user clicks Cancel:
        - clear selected_box
        - goto await_user_selection

  step regenerate_area:
    trigger: user submits prompt in prompt_for_regeneration
    input:
      image: current_image
      box: selected_box
      prompt: user_prompt
    
    action: |
      Call regenerate_text_area(image, box, prompt, DALLE_ENDPOINT)
      Receive patch_image as result
      Set status = Regenerating
    
    functions:
      - regenerate_text_area from SPEC.md
    
    ui:
      - show progress spinner: "Generating new text..."
      - show prompt text below spinner
      - allow cancel button
    
    timeout: 60 seconds
    
    on_success: goto merge_and_display
    on_error:
      - set error_message = "Image generation failed. Please try a different prompt."
      - goto prompt_for_regeneration
    on_timeout:
      - set error_message = "Generation is taking too long. Please try again."
      - goto prompt_for_regeneration
    on_cancel:
      - goto prompt_for_regeneration

  step merge_and_display:
    trigger: automatic after regenerate_area
    input:
      original: current_image
      patch: patch_image (from regenerate_area)
      box: selected_box
    
    action: |
      Call merge_patch(original, patch, box, blend_mode="feather", feather_radius=5)
      Set final_image = merged_result
      Set status = Complete
    
    functions:
      - merge_patch from SPEC.md
    
    ui:
      - show final_image
      - buttons: [Download, Regenerate Another Area, Start Over]
    
    on_success: goto complete_state
    on_error:
      - set error_message = "Failed to merge images. Please try again."
      - goto error_state

  step complete_state:
    trigger: automatic after merge_and_display
    input:
      image: final_image
    
    ui:
      - display final_image at full resolution
      - highlight: "Success! Your image is ready."
      - button: "Download Image" (primary)
      - button: "Regenerate Another Area" (secondary)
      - button: "Start Over" (tertiary)
    
    interaction:
      user clicks Download:
        - download final_image as PNG
        - show success toast: "Image downloaded!"
        - stay in complete_state
      
      user clicks "Regenerate Another Area":
        - keep current_image = final_image  # Use regenerated as base
        - goto detect_text_areas
      
      user clicks "Start Over":
        - clear all state
        - goto upload_image

  step error_state:
    trigger: on_error from any step
    input:
      message: error_message
    
    ui:
      - display error icon
      - show error_message in red text
      - button: "Try Again" (returns to previous step)
      - button: "Start Over" (goes to upload_image)
    
    interaction:
      user clicks "Try Again":
        - clear error_message
        - goto (previous_step)  # Return to step that caused error
      
      user clicks "Start Over":
        - clear all state
        - goto upload_image

invariants:
  - current_image must be set before detect_text_areas
  - selected_box must be in detected_boxes
  - final_image only exists after merge_and_display succeeds
  - status transitions are monotonic (no cycles except via Start Over)

error_handling:
  ModelError:
    message: "AI model unavailable. Please try again later."
    recoverable: true
    action: goto error_state
  
  ValidationError:
    message: "Invalid input. Please check your data."
    recoverable: true
    action: show inline error, stay in current step
  
  TimeoutError:
    message: "Operation timed out. Please try again."
    recoverable: true
    action: goto error_state
  
  NetworkError:
    message: "Connection failed. Check your internet."
    recoverable: true
    action: goto error_state

examples:
  - name: "happy path - single regeneration"
    steps:
      1. upload_image: {file: "test_image.png"}
      2. detect_text_areas: auto -> detected 3 boxes
      3. await_user_selection: user clicks box[0]
      4. prompt_for_regeneration: user enters "Hello World"
      5. regenerate_area: auto -> generates patch
      6. merge_and_display: auto -> creates final image
      7. complete_state: user downloads image
    expected_state:
      status: Complete
      final_image: exists
      detected_boxes: length = 3
  
  - name: "error recovery - detection timeout"
    steps:
      1. upload_image: {file: "test_image.png"}
      2. detect_text_areas: timeout after 30s
      3. error_state: shows "Detection is taking too long"
      4. user clicks "Start Over"
      5. goto upload_image
    expected_state:
      status: Idle
      current_image: null
  
  - name: "multiple regenerations"
    steps:
      1. upload_image: {file: "test_image.png"}
      2. detect_text_areas: auto -> detected 2 boxes
      3. await_user_selection: user clicks box[0]
      4. prompt_for_regeneration: user enters "First text"
      5. regenerate_area: auto -> generates patch
      6. merge_and_display: auto -> creates final image
      7. complete_state: user clicks "Regenerate Another Area"
      8. detect_text_areas: auto -> detected 2 boxes (using final_image as base)
      9. await_user_selection: user clicks box[1]
      10. prompt_for_regeneration: user enters "Second text"
      11. regenerate_area: auto -> generates patch
      12. merge_and_display: auto -> creates final image
    expected_state:
      status: Complete
      final_image: exists (with both regenerations applied)
```

---

## Canonical AST (Internal Representation)

All workflow syntaxes parse to this structure:

```python
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Literal
from enum import Enum

@dataclass
class StateVariable:
    """A piece of state that flows through the workflow."""
    name: str
    type: Type  # From SPEC.md Type system
    initial_value: Optional[Any] = None

@dataclass
class Validation:
    """Validation rule for a step."""
    condition: Expr  # From SPEC.md Expr system
    error_message: Optional[str] = None

@dataclass
class UISpec:
    """UI requirements for a step (not implementation)."""
    elements: List[str]  # ["show progress spinner", "allow cancel button"]
    interactions: Optional[Dict[str, Any]] = None

@dataclass
class Transition:
    """State transition from one step to another."""
    trigger: Literal["on_success", "on_error", "on_timeout", "on_cancel", "on_validation_error"]
    target_step: str
    condition: Optional[Expr] = None
    actions: List[str] = field(default_factory=list)  # State updates before transition

@dataclass
class Interaction:
    """User interaction specification."""
    event: str  # "user clicks Submit", "user clicks box"
    validation: Optional[List[Validation]] = None
    actions: List[str] = field(default_factory=list)
    target_step: Optional[str] = None

@dataclass
class Step:
    """A single step in the workflow."""
    name: str
    trigger: str  # "automatic", "user uploads file", "user clicks button"
    inputs: Dict[str, Type]  # What data this step needs
    action: Optional[str] = None  # Description of what happens
    functions: List[str] = field(default_factory=list)  # References to SPEC.md functions
    ui: Optional[UISpec] = None
    interactions: List[Interaction] = field(default_factory=list)
    validations: List[Validation] = field(default_factory=list)
    transitions: List[Transition] = field(default_factory=list)
    timeout: Optional[int] = None  # Seconds
    
@dataclass
class ErrorHandler:
    """Error handling specification."""
    error_type: str  # "ModelError", "ValidationError", etc.
    message: str
    recoverable: bool
    action: str  # "goto error_state", "show inline error"

@dataclass
class WorkflowExample:
    """Example execution trace for testing."""
    name: str
    steps: List[Dict[str, Any]]  # Sequence of step executions
    expected_state: Dict[str, Any]  # Final state after execution

@dataclass
class WorkflowSpec:
    """The complete workflow specification."""
    spec_version: str  # "0.2"
    name: str
    description: str
    state_variables: List[StateVariable]
    steps: List[Step]
    invariants: List[Expr]
    error_handlers: List[ErrorHandler]
    examples: List[WorkflowExample]
    metadata: Dict[str, Any] = field(default_factory=dict)
```

---

## Transpilation Strategy

### Target: Python (State Machine Implementation)

**Input:** Workflow spec (markdown or JSON)

**Output:**
1. State management class
2. Step methods
3. Transition logic
4. UI event handlers (stubs)
5. Integration tests from examples

**Example Output:**

```python
from enum import Enum
from dataclasses import dataclass
from typing import Optional, List, Callable

class Status(Enum):
    IDLE = "Idle"
    DETECTING = "Detecting"
    WAITING_FOR_SELECTION = "WaitingForSelection"
    REGENERATING = "Regenerating"
    COMPLETE = "Complete"
    ERROR = "Error"

@dataclass
class BoundingBox:
    x: int
    y: int
    width: int
    height: int
    confidence: float

class ImageTextRegenerationWorkflow:
    """Generated from workflow spec: ImageTextRegenerationApp"""
    
    def __init__(self):
        # State variables
        self.current_image: Optional[Image] = None
        self.detected_boxes: List[BoundingBox] = []
        self.selected_box: Optional[BoundingBox] = None
        self.user_prompt: Optional[str] = None
        self.final_image: Optional[Image] = None
        self.status: Status = Status.IDLE
        self.error_message: Optional[str] = None
        
        # Step tracking
        self.current_step: str = "upload_image"
        self.previous_step: Optional[str] = None
        
        # UI callbacks (set by framework)
        self.on_ui_update: Optional[Callable] = None
        self.on_error: Optional[Callable] = None
    
    def step_upload_image(self, file: File) -> bool:
        """Step: upload_image
        Trigger: user uploads file
        """
        self.previous_step = self.current_step
        self.current_step = "upload_image"
        
        # Validation
        if file.size > 10_000_000:
            self._handle_validation_error("Invalid file. Must be under 10MB.")
            return False
        
        if file.type not in ["image/png", "image/jpeg", "image/webp"]:
            self._handle_validation_error("Invalid file type. Must be PNG/JPEG/WebP.")
            return False
        
        # Action
        try:
            self.current_image = load_image(file)
            self.status = Status.DETECTING
            
            # UI update
            if self.on_ui_update:
                self.on_ui_update("show_progress", "Detecting text areas...")
            
            # Transition
            return self.step_detect_text_areas()
            
        except Exception as e:
            self._handle_error(f"Failed to load image: {e}")
            return False
    
    def step_detect_text_areas(self) -> bool:
        """Step: detect_text_areas
        Trigger: automatic after upload_image
        """
        self.previous_step = self.current_step
        self.current_step = "detect_text_areas"
        
        # Precondition check
        assert self.current_image is not None, "Invariant violated: current_image required"
        
        # Action
        try:
            # Call referenced function from SPEC.md
            result = detect_text_areas(
                self.current_image, 
                YOLO_ENDPOINT, 
                confidence_threshold=0.7
            )
            
            self.detected_boxes = result
            self.status = Status.WAITING_FOR_SELECTION
            
            # Transition
            return self.step_await_user_selection()
            
        except TimeoutError:
            self.error_message = "Detection is taking too long. Please try again."
            self.status = Status.ERROR
            return self.step_error_state()
            
        except Exception as e:
            self.error_message = f"Text detection failed: {e}"
            self.status = Status.ERROR
            return self.step_error_state()
    
    def step_await_user_selection(self) -> bool:
        """Step: await_user_selection
        Trigger: automatic after detect_text_areas
        
        This step waits for user interaction, so it returns and yields control to UI.
        """
        self.previous_step = self.current_step
        self.current_step = "await_user_selection"
        
        # Validation
        if len(self.detected_boxes) == 0:
            if self.on_ui_update:
                self.on_ui_update(
                    "show_message", 
                    "No text detected. Try a different image or adjust settings."
                )
            return False
        
        # UI update
        if self.on_ui_update:
            self.on_ui_update("display_boxes", {
                "image": self.current_image,
                "boxes": self.detected_boxes
            })
        
        # Wait for user interaction (handled by on_box_clicked, on_try_different_image)
        return True
    
    def on_box_clicked(self, box: BoundingBox) -> bool:
        """Interaction handler: user clicks on box"""
        if self.current_step != "await_user_selection":
            return False
        
        self.selected_box = box
        return self.step_prompt_for_regeneration()
    
    def on_try_different_image_clicked(self) -> bool:
        """Interaction handler: user clicks "Try Different Image" """
        self._clear_state()
        return self.step_upload_image()
    
    def step_prompt_for_regeneration(self) -> bool:
        """Step: prompt_for_regeneration
        Trigger: user selects box in await_user_selection
        
        Waits for user to submit prompt.
        """
        self.previous_step = self.current_step
        self.current_step = "prompt_for_regeneration"
        
        # UI update
        if self.on_ui_update:
            self.on_ui_update("show_prompt_dialog", {
                "box": self.selected_box,
                "image": self.current_image
            })
        
        # Wait for user interaction (handled by on_prompt_submitted)
        return True
    
    def on_prompt_submitted(self, prompt: str) -> bool:
        """Interaction handler: user submits prompt"""
        if self.current_step != "prompt_for_regeneration":
            return False
        
        # Validation
        if len(prompt) < 1 or len(prompt) > 500:
            if self.on_ui_update:
                self.on_ui_update("show_inline_error", "Prompt must be 1-500 characters")
            return False
        
        self.user_prompt = prompt
        return self.step_regenerate_area()
    
    def step_regenerate_area(self) -> bool:
        """Step: regenerate_area
        Trigger: user submits prompt
        """
        self.previous_step = self.current_step
        self.current_step = "regenerate_area"
        self.status = Status.REGENERATING
        
        # UI update
        if self.on_ui_update:
            self.on_ui_update("show_progress", f"Generating: {self.user_prompt}")
        
        # Action
        try:
            patch_image = regenerate_text_area(
                self.current_image,
                self.selected_box,
                self.user_prompt,
                DALLE_ENDPOINT
            )
            
            # Store patch for next step
            self._patch_image = patch_image
            
            return self.step_merge_and_display()
            
        except TimeoutError:
            self.error_message = "Generation is taking too long. Please try again."
            return self.step_prompt_for_regeneration()
            
        except Exception as e:
            self.error_message = f"Image generation failed: {e}"
            return self.step_prompt_for_regeneration()
    
    def step_merge_and_display(self) -> bool:
        """Step: merge_and_display
        Trigger: automatic after regenerate_area
        """
        self.previous_step = self.current_step
        self.current_step = "merge_and_display"
        
        try:
            self.final_image = merge_patch(
                self.current_image,
                self._patch_image,
                self.selected_box,
                blend_mode="feather",
                feather_radius=5
            )
            
            self.status = Status.COMPLETE
            return self.step_complete_state()
            
        except Exception as e:
            self.error_message = f"Failed to merge images: {e}"
            self.status = Status.ERROR
            return self.step_error_state()
    
    def step_complete_state(self) -> bool:
        """Step: complete_state
        Trigger: automatic after merge_and_display
        
        Waits for user to download, regenerate another area, or start over.
        """
        self.previous_step = self.current_step
        self.current_step = "complete_state"
        
        # UI update
        if self.on_ui_update:
            self.on_ui_update("show_complete", {
                "image": self.final_image,
                "message": "Success! Your image is ready."
            })
        
        return True
    
    def on_download_clicked(self) -> bool:
        """Interaction handler: user downloads image"""
        if self.current_step != "complete_state":
            return False
        
        # Trigger download
        download_image(self.final_image, format="PNG")
        
        if self.on_ui_update:
            self.on_ui_update("show_toast", "Image downloaded!")
        
        return True
    
    def on_regenerate_another_area_clicked(self) -> bool:
        """Interaction handler: user wants to regenerate another area"""
        if self.current_step != "complete_state":
            return False
        
        # Use final image as new base
        self.current_image = self.final_image
        self.detected_boxes = []
        self.selected_box = None
        self.user_prompt = None
        
        return self.step_detect_text_areas()
    
    def on_start_over_clicked(self) -> bool:
        """Interaction handler: user wants to start over"""
        self._clear_state()
        self.current_step = "upload_image"
        
        if self.on_ui_update:
            self.on_ui_update("show_upload_dialog", {})
        
        return True
    
    def step_error_state(self) -> bool:
        """Step: error_state
        Trigger: on_error from any step
        """
        self.current_step = "error_state"
        self.status = Status.ERROR
        
        # UI update
        if self.on_ui_update:
            self.on_ui_update("show_error", {
                "message": self.error_message,
                "can_retry": True
            })
        
        return True
    
    def on_try_again_clicked(self) -> bool:
        """Interaction handler: retry from error state"""
        if self.current_step != "error_state":
            return False
        
        self.error_message = None
        
        # Return to previous step
        if self.previous_step:
            self.current_step = self.previous_step
            return True
        
        return False
    
    def _clear_state(self):
        """Reset all state variables"""
        self.current_image = None
        self.detected_boxes = []
        self.selected_box = None
        self.user_prompt = None
        self.final_image = None
        self.status = Status.IDLE
        self.error_message = None
    
    def _handle_validation_error(self, message: str):
        """Handle validation errors"""
        if self.on_error:
            self.on_error(message)
    
    def _handle_error(self, message: str):
        """Handle general errors"""
        self.error_message = message
        self.status = Status.ERROR
        if self.on_error:
            self.on_error(message)
```

**Generated Tests:**

```python
import pytest
from workflow import ImageTextRegenerationWorkflow, Status

def test_happy_path_single_regeneration():
    """Example: happy path - single regeneration"""
    workflow = ImageTextRegenerationWorkflow()
    
    # Step 1: upload_image
    assert workflow.step_upload_image(create_test_file("test_image.png"))
    
    # Workflow auto-progresses through detect_text_areas
    assert workflow.status == Status.WAITING_FOR_SELECTION
    assert len(workflow.detected_boxes) == 3
    
    # Step 3: user clicks box[0]
    assert workflow.on_box_clicked(workflow.detected_boxes[0])
    
    # Step 4: user enters prompt
    assert workflow.on_prompt_submitted("Hello World")
    
    # Workflow auto-progresses through regenerate_area and merge_and_display
    assert workflow.status == Status.COMPLETE
    assert workflow.final_image is not None
    
def test_error_recovery_detection_timeout():
    """Example: error recovery - detection timeout"""
    workflow = ImageTextRegenerationWorkflow()
    
    # Mock timeout
    with mock_timeout("detect_text_areas", 30):
        workflow.step_upload_image(create_test_file("test_image.png"))
    
    assert workflow.status == Status.ERROR
    assert "taking too long" in workflow.error_message
    
    # User clicks start over
    assert workflow.on_start_over_clicked()
    assert workflow.status == Status.IDLE
    assert workflow.current_image is None

def test_multiple_regenerations():
    """Example: multiple regenerations"""
    workflow = ImageTextRegenerationWorkflow()
    
    # First regeneration
    workflow.step_upload_image(create_test_file("test_image.png"))
    workflow.on_box_clicked(workflow.detected_boxes[0])
    workflow.on_prompt_submitted("First text")
    
    assert workflow.status == Status.COMPLETE
    first_result = workflow.final_image
    
    # Regenerate another area
    workflow.on_regenerate_another_area_clicked()
    workflow.on_box_clicked(workflow.detected_boxes[1])
    workflow.on_prompt_submitted("Second text")
    
    assert workflow.status == Status.COMPLETE
    assert workflow.final_image != first_result  # Different result
```

---

## Composition with SPEC.md Functions

Workflows reference functions by name:

```llang
step detect_text_areas:
  functions:
    - detect_text_areas from SPEC.md
```

**Transpiler behavior:**
1. Look up `detect_text_areas.llang` spec
2. Verify input types match workflow state
3. Generate function call with correct arguments
4. Verify output type matches workflow expectations

**Type checking example:**

```python
# From workflow
self.detected_boxes: List[BoundingBox]

# From detect_text_areas.llang spec
output: List<BoundingBox>

# Transpiler verifies: ✅ Types match
```

If types don't match, transpiler emits error at **spec time**, not runtime.

---

## UI Specification Philosophy

Workflows specify **WHAT UI is needed**, not HOW it looks:

**Good (Semantic):**
```llang
ui:
  - show progress spinner: "Detecting text areas..."
  - allow cancel button
```

**Bad (Implementation):**
```llang
ui:
  - render <div class="spinner">...</div>
  - button color: #FF0000
```

**Rationale:** UI rendering is target-specific (web, mobile, desktop). Workflows define the **contract** between logic and presentation.

**Target frameworks provide implementations:**
- React: `<ProgressSpinner message="..." onCancel={...} />`
- Flutter: `CircularProgressIndicator(label: "...")`
- CLI: `print("Detecting text areas... [Press Ctrl+C to cancel]")`

---

## Validation Rules

### 1. State Variables
- ✅ All state variables must be declared in `state:` section
- ✅ Cannot reference undeclared state
- ✅ Types must be valid (from SPEC.md type system)

### 2. Step References
- ✅ `goto target_step` must reference a valid step name
- ✅ No circular automatic transitions (causes infinite loop)
- ✅ At least one reachable terminal state

### 3. Function References
- ✅ `functions: - func_name from SPEC.md` must resolve to valid .llang file
- ✅ Input types must match state variables
- ✅ Output types must match expected state updates

### 4. Transitions
- ✅ Every step must have at least one transition
- ✅ Error handlers must be defined for all error types
- ✅ Timeouts must be positive integers

### 5. Examples
- ✅ Step sequences must be valid (all referenced steps exist)
- ✅ Expected state must match declared state variables
- ✅ At least one happy path example required

---

## Open Questions (To Resolve in v0.2)

### 1. Parallel Steps
Should workflows support concurrent execution?

```llang
step parallel_detection:
  parallel:
    - detect_text_areas(image)
    - detect_faces(image)
    - detect_objects(image)
  
  on_all_complete: merge_results
```

**Current stance:** Defer to v0.3. Keep v0.2 sequential only.

### 2. Subworkflows
Should workflows compose other workflows?

```llang
step process_image:
  subworkflow: ImageTextRegenerationApp
  input: {image: uploaded_image}
  on_complete: continue_main_workflow
```

**Current stance:** Defer to v0.3. Validate single-level workflows first.

### 3. Conditional Branching
How to express if/else in workflows?

```llang
step check_user_tier:
  action: check user subscription level
  
  on_premium: goto advanced_features
  on_free: goto basic_features
```

**Current stance:** Use `condition` in transitions (already supported).

---

## Success Metrics (8-Week Checkpoint)

**Quantitative:**
- ✅ 5+ workflow specs written and parsed successfully
- ✅ Generated state machine code is maintainable
- ✅ Integration tests from examples pass
- ✅ Type checking catches mismatches at spec time

**Qualitative:**
- ✅ Workflows force clearer thinking about orchestration
- ✅ Easier to review workflows than raw implementation code
- ✅ LLMs can generate workflow specs from natural language descriptions
- ✅ Transpiled code is debuggable and modifiable

**Key Question:** Does spec-first workflow design improve code quality compared to direct implementation?

---

## Immediate Next Steps

**This week:**
1. ✅ Finalize WORKFLOWS.md (this document)
2. ⬜ Implement WorkflowSpec AST in Python
3. ⬜ Write markdown → WorkflowSpec parser
4. ⬜ Hand-write 3 example workflows (image-editing app, checkout process, onboarding flow)

**Next 2 weeks:**
5. ⬜ Implement Python state machine transpiler
6. ⬜ Validate transpiled code quality
7. ⬜ Create STATEMACHINES.md (complementary to workflows)
8. ⬜ Create COMPONENTS.md (UI component specs)

---

## Appendix: Comparison to Existing Tools

| Tool | Purpose | How Workflows Differ |
|------|---------|---------------------|
| **BPMN** | Business process modeling | More heavyweight, less LLM-friendly |
| **UML State Diagrams** | State machine visualization | More visual, less executable |
| **AWS Step Functions** | Cloud orchestration | Cloud-specific, not language-agnostic |
| **GitHub Actions** | CI/CD workflows | CI-specific, YAML-based |
| **Redux** | UI state management | Code-level, not spec-level |

**Lambda Lang Workflows** sit between architecture diagrams and implementation code:
- **Higher-level than code:** Reviewable, testable, language-agnostic
- **Lower-level than diagrams:** Precise, executable, type-checked
- **LLM-optimized:** Designed for AI-assisted development

---

## Document Status

**Version:** 0.2.0-experimental  
**Status:** Draft - Active Development  
**Depends On:** SPEC.md v0.1 (function specifications)  
**Complements:** STATEMACHINES.md (coming), COMPONENTS.md (coming)  
**Next Review:** After 3 workflow specs validated

---

*This specification extends Lambda Lang to multi-step orchestration while maintaining the core philosophy: structured thinking produces better code.*

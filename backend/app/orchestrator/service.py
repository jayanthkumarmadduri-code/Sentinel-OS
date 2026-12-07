from typing import Any

from app.ai.service import AIService, AIServiceProviderError
from app.computer.service import ComputerService
from app.core.config import settings
from app.core.logging import get_logger
from app.orchestrator.execution import ExecutionObservation, ExecutionState, ExecutionStatus
from app.orchestrator.models import OrchestrationRequest, OrchestrationResult, TaskIntent
from app.orchestrator.planner import Planner
from app.orchestrator.tool_selection import ToolValidationError
from app.orchestrator.verifier import ToolVerifier
from app.tools import ToolRegistry
from app.vision.models import ImageInput
from app.vision.service import VisionService
from app.voice.models import AudioInput
from app.voice.service import VoiceService

logger = get_logger(__name__)


class SentinelOrchestrator:
    """Coordinates AI requests through intent classification and planning with execution lifecycle."""

    def __init__(
        self,
        ai_service: AIService | None,
        tool_registry: ToolRegistry | None = None,
        use_model_selection: bool = False,
        memory_service: Any = None,
        user_id: int | None = None,
        vision_service: VisionService | None = None,
        voice_service: VoiceService | None = None,
        computer_service: ComputerService | None = None,
    ):
        self.ai_service = ai_service
        self.planner = Planner(ai_service=ai_service, use_model_selection=use_model_selection)
        self.tool_registry = tool_registry
        self.verifier = ToolVerifier()
        self.memory_service = memory_service
        self.user_id = user_id
        self.vision_service = vision_service
        self.voice_service = voice_service
        self.computer_service = computer_service

    def _detect_explicit_remember_request(self, message: str) -> tuple[bool, str | None]:
        """Detect explicit remember requests with deterministic intent detection.

        Returns:
            (is_remember_request, extracted_content) tuple.
            extracted_content is the content to remember, or None if not a remember request.

        Examples that return (True, content):
            "Remember that I prefer dark mode." -> (True, "I prefer dark mode")
            "Remember my favorite language is Python." -> (True, "my favorite language is Python")
            "Please remember that I prefer metro." -> (True, "I prefer metro")

        Examples that return (False, None):
            "I like dark mode." -> (False, None)
            "My favorite language is Python." -> (False, None)
            "I usually take the metro." -> (False, None)
        """
        if not message or not message.strip():
            return False, None

        message_lower = message.lower().strip()

        # Deterministic patterns for explicit remember requests
        # Order matters - more specific patterns first
        remember_patterns = [
            "please remember that",
            "please remember my",
            "please remember i",
            "remember that",
            "remember my",
            "remember i",
        ]

        # Check if message starts with any remember pattern
        for pattern in remember_patterns:
            if message_lower.startswith(pattern):
                # Extract content after the pattern
                # For "remember that I prefer dark mode" -> extract "I prefer dark mode"
                # For "remember my favorite language is Python" -> extract "my favorite language is Python"
                content_start = len(pattern)
                extracted = message[content_start:].strip()

                # Fail closed if extraction is empty or too short
                if not extracted or len(extracted) < 3:
                    return False, None

                # Conservative extraction - only remove "that" when pattern ends with "that"
                # For "remember that", remove the leading "that"
                # For "remember my", keep "my"
                if pattern.endswith("that") and extracted.lower().startswith("that "):
                    extracted = extracted[5:].strip()

                return True, extracted

        return False, None

    def process_request(self, request: OrchestrationRequest) -> OrchestrationResult:
        """Process a user request through the orchestration pipeline with execution lifecycle."""
        # Initialize execution state
        state = ExecutionState(
            intent="unknown",
            status=ExecutionStatus.PLANNED,
        )

        try:
            # Step 1: Detect explicit remember requests (deterministic, no LLM)
            is_remember_request, extracted_content = self._detect_explicit_remember_request(request.message)

            # Step 2: Handle explicit remember request through MemoryService
            if is_remember_request and self.memory_service and self.user_id and settings.MEMORY_ENABLED:
                try:
                    # Use safe default memory type "fact" for explicit remember requests
                    memory_type = "fact"
                    memory_record = self.memory_service.remember(
                        self.user_id, memory_type, extracted_content
                    )
                    logger.info("Created explicit memory for user %s: %s", self.user_id, memory_type)

                    # Still add to short-term memory for conversation context
                    self.memory_service.add_conversation_message(
                        self.user_id, "user", request.message
                    )
                    self.memory_service.add_conversation_message(
                        self.user_id, "assistant", f"I've remembered that {extracted_content}"
                    )

                    return OrchestrationResult(
                        response=f"I've remembered that {extracted_content}",
                        intent=TaskIntent.CONVERSATION,
                        requires_tool=False,
                        tool_name=None,
                        status="completed",
                    )
                except Exception as exc:
                    # Memory creation failure should not block orchestration
                    logger.warning("Explicit memory creation failed: %s", exc)
                    # Fall through to normal conversation flow

            # Step 3: Plan how to handle the request
            decision = self.planner.plan(request)
            state.intent = decision.intent.value

            # Step 4: If tool is required, execute the lifecycle
            if decision.requires_tool:
                return self._execute_tool_lifecycle(request, decision, state)

            # Step 5: Generate response through AIService (no tool needed)
            if not self.ai_service:
                return OrchestrationResult(
                    response="AI service is not available",
                    intent=decision.intent,
                    requires_tool=False,
                    tool_name=decision.tool_name,
                    status="failed",
                )

            # Retrieve conversation history if memory service is available
            conversation_history = None
            if self.memory_service and self.user_id:
                try:
                    history = self.memory_service.get_conversation_history(
                        self.user_id, limit=settings.MEMORY_SHORT_TERM_LIMIT
                    )
                    if history:
                        # Convert to AIService format
                        from app.ai.base import ConversationMessage
                        conversation_history = [
                            ConversationMessage(role=msg["role"], content=msg["content"])
                            for msg in history
                        ]
                except Exception as exc:
                    # Memory retrieval failure should not block orchestration
                    logger.warning("Memory retrieval failed: %s", exc)
                    conversation_history = None

            ai_response = self.ai_service.generate_response(
                message=request.message,
                conversation_history=conversation_history,
            )

            # Add user message to short-term memory if available
            if self.memory_service and self.user_id:
                try:
                    self.memory_service.add_conversation_message(
                        self.user_id, "user", request.message
                    )
                    self.memory_service.add_conversation_message(
                        self.user_id, "assistant", ai_response.response
                    )
                except Exception as exc:
                    # Memory update failure should not block response
                    logger.warning("Memory update failed: %s", exc)

            return OrchestrationResult(
                response=ai_response.response,
                intent=decision.intent,
                requires_tool=False,
                tool_name=decision.tool_name,
                status="completed",
            )

        except Exception as exc:
            state.status = ExecutionStatus.FAILED
            state.failure_reason = str(exc)
            return OrchestrationResult(
                response=f"Orchestration failed: {str(exc)}",
                intent=TaskIntent.CONVERSATION,
                requires_tool=False,
                status="failed",
            )

    def _execute_tool_lifecycle(self, request: OrchestrationRequest, decision, state: ExecutionState) -> OrchestrationResult:
        """Execute the complete tool lifecycle: plan → validate → execute → observe → verify → respond."""
        
        # Step 1: Validation
        state.status = ExecutionStatus.VALIDATING
        if not self.tool_registry:
            return OrchestrationResult(
                response=f"This request requires a tool: {decision.tool_name or 'unknown'}. Tool execution is not available.",
                intent=decision.intent,
                requires_tool=True,
                tool_name=decision.tool_name,
                status="awaiting_tool",
            )
        
        # Validate tool selection with the planner-extracted parameters.
        # Additive: tools without parameters (and unparsed requests) still
        # validate against an empty mapping and fail closed as before.
        tool_parameters = dict(getattr(decision, "parameters", None) or {})
        is_valid, validation_error = self.tool_registry.validate_tool_selection(
            decision.tool_name, tool_parameters
        )
        
        if not is_valid:
            state.status = ExecutionStatus.FAILED
            state.failure_reason = validation_error
            return OrchestrationResult(
                response=f"Tool validation failed: {validation_error or 'Invalid tool selection'}",
                intent=decision.intent,
                requires_tool=False,
                tool_name=decision.tool_name,
                status="failed",
            )
        
        # Check execution limit
        if not state.can_execute():
            return OrchestrationResult(
                response="Maximum tool execution limit reached",
                intent=decision.intent,
                requires_tool=False,
                tool_name=decision.tool_name,
                status="failed",
            )
        
        # Step 2: Execution
        state.status = ExecutionStatus.EXECUTING
        state.selected_tool = decision.tool_name
        state.tool_parameters = dict(tool_parameters)
        state.increment_execution()

        # The registry records parameter NAMES only; values are never persisted.
        tool_result = self.tool_registry.execute(
            decision.tool_name,
            _audit_user_id=self.user_id,
            **tool_parameters,
        )
        
        # Step 3: Observation
        state.status = ExecutionStatus.OBSERVING
        observation = ExecutionObservation(
            tool_name=decision.tool_name,
            success=tool_result.success,
            data=tool_result.data,
            error=tool_result.error,
        )
        state.add_observation(observation)
        
        if not tool_result.success:
            state.status = ExecutionStatus.FAILED
            state.failure_reason = tool_result.error
            return OrchestrationResult(
                response=f"Tool execution failed: {tool_result.error}",
                intent=decision.intent,
                requires_tool=False,
                tool_name=decision.tool_name,
                status="failed",
            )
        
        # Step 4: Verification
        state.status = ExecutionStatus.VERIFYING
        is_verified, verification_error = self.verifier.verify(observation)
        state.verification_status = "passed" if is_verified else "failed"
        
        if not is_verified:
            state.status = ExecutionStatus.FAILED
            state.failure_reason = verification_error
            return OrchestrationResult(
                response=f"Tool verification failed: {verification_error}",
                intent=decision.intent,
                requires_tool=False,
                tool_name=decision.tool_name,
                status="failed",
            )
        
        # Step 5: Response
        state.status = ExecutionStatus.COMPLETED
        tool_context = self._format_tool_result(tool_result)
        
        # Generate AI response with tool context if AIService is available
        if self.ai_service:
            ai_response = self.ai_service.generate_response(
                message=request.message,
                conversation_history=None,
            )
            
            return OrchestrationResult(
                response=f"{ai_response.response}\n\n[System Info]\n{tool_context}",
                intent=decision.intent,
                requires_tool=False,
                tool_name=decision.tool_name,
                status="completed",
            )
        else:
            # No AIService, return tool result only
            return OrchestrationResult(
                response=f"System Info:\n{tool_context}",
                intent=decision.intent,
                requires_tool=False,
                tool_name=decision.tool_name,
                status="completed",
            )

    def _format_tool_result(self, tool_result) -> str:
        """Format tool result for display."""
        if isinstance(tool_result.data, dict):
            return "\n".join(f"{k}: {v}" for k, v in tool_result.data.items())
        return str(tool_result.data) if tool_result.data else "No data"

    def process_visual_request(
        self,
        image_input: ImageInput,
        instruction: str | None = None,
    ) -> OrchestrationResult:
        """Process a visual request through VisionService and AIService.
        
        This is a dedicated observation-only path for visual analysis that does not
        use the tool execution lifecycle or create long-term memory.
        
        Args:
            image_input: Validated image input
            instruction: Optional instruction for vision analysis
            
        Returns:
            OrchestrationResult with AI response incorporating visual context
        """
        if not self.vision_service:
            return OrchestrationResult(
                response="Vision service is not available",
                intent=TaskIntent.QUESTION,
                requires_tool=False,
                tool_name=None,
                status="failed",
            )

        if not self.ai_service:
            return OrchestrationResult(
                response="AI service is not available for visual reasoning",
                intent=TaskIntent.QUESTION,
                requires_tool=False,
                tool_name=None,
                status="failed",
            )

        try:
            # Step 1: Analyze image through VisionService
            vision_response = self.vision_service.analyze_image(image_input, instruction)
            
            # Step 2: Format visual observation for AI context
            visual_context = self._format_visual_observation(vision_response.observation)
            
            # Step 3: Generate AI response with visual context
            message_with_context = f"Visual analysis instruction: {instruction or 'Analyze this image'}\n\nVisual observation: {visual_context}"
            
            ai_response = self.ai_service.generate_response(
                message=message_with_context,
                conversation_history=None,
            )
            
            # Step 4: Add to short-term memory if available (for conversation context only)
            if self.memory_service and self.user_id:
                try:
                    self.memory_service.add_conversation_message(
                        self.user_id, "user", f"[Image analysis: {instruction or 'analyze'}]"
                    )
                    self.memory_service.add_conversation_message(
                        self.user_id, "assistant", ai_response.response
                    )
                except Exception as exc:
                    logger.warning("Memory update failed for visual request: %s", exc)
            
            return OrchestrationResult(
                response=ai_response.response,
                intent=TaskIntent.QUESTION,
                requires_tool=False,
                tool_name=None,
                status="completed",
            )
            
        except Exception as exc:
            logger.exception("Visual request processing failed")
            return OrchestrationResult(
                response=f"Visual analysis failed: {str(exc)}",
                intent=TaskIntent.QUESTION,
                requires_tool=False,
                tool_name=None,
                status="failed",
            )

    def _format_visual_observation(self, observation: dict) -> str:
        """Format visual observation for AI context."""
        description = observation.get("description", "No description available")
        elements = observation.get("elements", [])
        text = observation.get("text", [])
        confidence = observation.get("confidence")
        
        context_parts = [f"Description: {description}"]
        
        if elements:
            context_parts.append(f"Detected elements: {len(elements)} items")
        
        if text:
            context_parts.append(f"Visible text: {', '.join(text[:5])}")  # Limit to first 5 items
        
        if confidence is not None:
            context_parts.append(f"Confidence: {confidence}")
        
        return " | ".join(context_parts)

    def process_voice_request(
        self,
        audio_input: AudioInput,
    ) -> OrchestrationResult:
        """Process a voice request through VoiceService and orchestrator.
        
        This is a dedicated observation-only path for voice input that transcribes
        audio to text and processes it through the existing orchestration pipeline.
        
        Args:
            audio_input: Validated audio input
            
        Returns:
            OrchestrationResult with AI response and synthesized audio output
        """
        if not self.voice_service:
            return OrchestrationResult(
                response="Voice service is not available",
                intent=TaskIntent.CONVERSATION,
                requires_tool=False,
                tool_name=None,
                status="failed",
            )

        if not self.ai_service:
            return OrchestrationResult(
                response="AI service is not available for voice processing",
                intent=TaskIntent.CONVERSATION,
                requires_tool=False,
                tool_name=None,
                status="failed",
            )

        try:
            # Step 1: Transcribe audio through VoiceService
            voice_response = self.voice_service.transcribe(audio_input)
            transcript = voice_response.data.get("text", "")
            
            if not transcript:
                return OrchestrationResult(
                    response="Audio transcription failed or produced empty transcript",
                    intent=TaskIntent.CONVERSATION,
                    requires_tool=False,
                    tool_name=None,
                    status="failed",
                )
            
            # Step 2: Process transcript through existing orchestration pipeline
            orchestration_request = OrchestrationRequest(message=transcript)
            result = self.process_request(orchestration_request)
            
            # Step 3: Synthesize response to audio (optional - return metadata for now)
            # In Phase 8A, we return the transcript-based response without actual audio synthesis
            # This provides the foundation for full audio output in later phases
            
            return result

        except Exception as exc:
            logger.exception("Voice request processing failed")
            return OrchestrationResult(
                response=f"Voice processing failed: {str(exc)}",
                intent=TaskIntent.CONVERSATION,
                requires_tool=False,
                tool_name=None,
                status="failed",
            )

    def process_computer_request(
        self,
        action_type: str,
        parameters: dict,
        confirmation_granted: bool = False,
    ) -> OrchestrationResult:
        """Process a computer-use request through ComputerService.

        This is a dedicated path for computer interaction that follows the
        execute → observe → verify lifecycle through the existing tool system.

        Args:
            action_type: Type of computer action (screen_capture, mouse_move, etc.)
            parameters: Action-specific parameters
            confirmation_granted: Whether confirmation was granted for this action

        Returns:
            OrchestrationResult with computer action result
        """
        if not self.computer_service:
            return OrchestrationResult(
                response="Computer service is not available",
                intent=TaskIntent.QUESTION,
                requires_tool=False,
                tool_name=None,
                status="failed",
            )

        try:
            # Build computer action
            from app.computer.models import ComputerAction
            from app.computer.permissions import get_required_permission, get_permission_level

            # Get required permission and level
            required_permission = get_required_permission(action_type)
            permission_level = get_permission_level(required_permission)

            # Build action
            computer_action = ComputerAction(
                action_type=action_type,
                parameters=parameters,
                permission=required_permission.value,
                confirmation_required=action_type in ["mouse_click", "key_press", "text_input"],
                safety_level=permission_level.value,
            )

            # Execute through computer service. Phase 12D: the acting user's
            # identity is threaded through so per-user permission enforcement
            # (PERMISSIONS_ENFORCED=true) evaluates the correct user's grants.
            computer_result = self.computer_service.execute_action(
                action=computer_action,
                confirmation_granted=confirmation_granted,
                user_id=self.user_id,
            )

            # Format result for orchestrator response
            if computer_result.success:
                return OrchestrationResult(
                    response=f"Computer action '{action_type}' completed successfully",
                    intent=TaskIntent.QUESTION,
                    requires_tool=False,
                    tool_name="computer_use",
                    status="completed",
                )
            else:
                # Check if confirmation is required
                if computer_result.requires_confirmation and not computer_result.confirmation_granted:
                    return OrchestrationResult(
                        response=f"Computer action '{action_type}' requires confirmation",
                        intent=TaskIntent.QUESTION,
                        requires_tool=False,
                        tool_name="computer_use",
                        status="awaiting_confirmation",
                    )
                else:
                    return OrchestrationResult(
                        response=f"Computer action failed: {computer_result.error}",
                        intent=TaskIntent.QUESTION,
                        requires_tool=False,
                        tool_name="computer_use",
                        status="failed",
                    )

        except Exception as exc:
            logger.exception("Computer request processing failed")
            return OrchestrationResult(
                response=f"Computer action failed: {str(exc)}",
                intent=TaskIntent.QUESTION,
                requires_tool=False,
                tool_name="computer_use",
                status="failed",
            )

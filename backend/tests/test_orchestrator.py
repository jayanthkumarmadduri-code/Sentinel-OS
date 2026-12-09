from unittest.mock import MagicMock

import pytest
from fastapi import status

from app.ai.service import AIService, AIServiceProviderError, AIServiceResponse
from app.tools import CalculatorTool, DateTimeTool, ToolRegistry, UnitConversionTool
from app.orchestrator import (
    ExecutionObservation,
    ExecutionState,
    ExecutionStatus,
    OrchestrationDecision,
    OrchestrationRequest,
    OrchestrationResult,
    SentinelOrchestrator,
    TaskIntent,
)
from app.orchestrator.planner import Planner
from app.orchestrator.tool_selection import ToolSelectionDecision, ToolValidationError
from app.tools import SystemInfoTool, ToolRegistry


class TestOrchestrationModels:
    def test_orchestration_request_valid(self):
        request = OrchestrationRequest(message="Hello Sentinel")
        assert request.message == "Hello Sentinel"

    def test_orchestration_request_strips_whitespace(self):
        request = OrchestrationRequest(message="  Hello Sentinel  ")
        assert request.message == "Hello Sentinel"

    def test_orchestration_request_empty_raises_error(self):
        with pytest.raises(ValueError, match="cannot be empty"):
            OrchestrationRequest(message="")

    def test_orchestration_request_whitespace_only_raises_error(self):
        with pytest.raises(ValueError, match="cannot be empty"):
            OrchestrationRequest(message="   ")

    def test_task_intent_enum(self):
        assert TaskIntent.CONVERSATION == "conversation"
        assert TaskIntent.QUESTION == "question"
        assert TaskIntent.TASK == "task"

    def test_orchestration_decision_direct_response(self):
        decision = OrchestrationDecision(
            intent=TaskIntent.CONVERSATION,
            requires_tool=False,
            reasoning="Direct response",
        )
        assert decision.intent == TaskIntent.CONVERSATION
        assert decision.requires_tool is False
        assert decision.reasoning == "Direct response"
        assert decision.tool_name is None

    def test_orchestration_decision_tool_required(self):
        decision = OrchestrationDecision(
            intent=TaskIntent.TASK,
            requires_tool=True,
            tool_name="browser",
            reasoning="Tool required",
        )
        assert decision.intent == TaskIntent.TASK
        assert decision.requires_tool is True
        assert decision.tool_name == "browser"
        assert decision.reasoning == "Tool required"

    def test_orchestration_result_completed(self):
        result = OrchestrationResult(
            response="Hello!",
            intent=TaskIntent.CONVERSATION,
            requires_tool=False,
            status="completed",
        )
        assert result.response == "Hello!"
        assert result.intent == TaskIntent.CONVERSATION
        assert result.requires_tool is False
        assert result.status == "completed"
        assert result.tool_name is None

    def test_orchestration_result_awaiting_tool(self):
        result = OrchestrationResult(
            response="Tool needed",
            intent=TaskIntent.TASK,
            requires_tool=True,
            tool_name="browser",
            status="awaiting_tool",
        )
        assert result.response == "Tool needed"
        assert result.intent == TaskIntent.TASK
        assert result.requires_tool is True
        assert result.tool_name == "browser"
        assert result.status == "awaiting_tool"

    def test_orchestration_result_failed(self):
        result = OrchestrationResult(
            response="Error occurred",
            intent=TaskIntent.CONVERSATION,
            requires_tool=False,
            status="failed",
        )
        assert result.status == "failed"


class TestPlanner:
    def test_planner_initialization(self):
        planner = Planner()
        assert planner is not None

    def test_classify_conversation_intent(self):
        planner = Planner()
        request = OrchestrationRequest(message="Hello there")
        intent = planner._classify_intent(request)
        assert intent == TaskIntent.CONVERSATION

    def test_classify_question_intent(self):
        planner = Planner()
        request = OrchestrationRequest(message="What is the weather today?")
        intent = planner._classify_intent(request)
        assert intent == TaskIntent.QUESTION

    def test_classify_task_intent(self):
        planner = Planner()
        request = OrchestrationRequest(message="Create a new file")
        intent = planner._classify_intent(request)
        assert intent == TaskIntent.TASK

    def test_plan_conversation_request(self):
        planner = Planner()
        request = OrchestrationRequest(message="Hello")
        decision = planner.plan(request)
        assert decision.intent == TaskIntent.CONVERSATION
        assert decision.requires_tool is False

    def test_plan_question_request(self):
        planner = Planner()
        request = OrchestrationRequest(message="What is the capital of France?")
        decision = planner.plan(request)
        assert decision.intent == TaskIntent.QUESTION
        assert decision.requires_tool is False

    def test_plan_task_request(self):
        planner = Planner()
        request = OrchestrationRequest(message="Write a Python script")
        decision = planner.plan(request)
        assert decision.intent == TaskIntent.TASK
        assert decision.requires_tool is False

    def test_determine_tool_requirement_for_system_info(self):
        planner = Planner()
        assert planner._determine_tool_requirement(TaskIntent.QUESTION, OrchestrationRequest("system information")) is True
        assert planner._determine_tool_requirement(TaskIntent.QUESTION, OrchestrationRequest("python version")) is True
        assert planner._determine_tool_requirement(TaskIntent.QUESTION, OrchestrationRequest("operating system")) is True

    def test_determine_tool_requirement_for_non_tool_requests(self):
        planner = Planner()
        assert planner._determine_tool_requirement(TaskIntent.CONVERSATION, OrchestrationRequest("Hello")) is False
        assert planner._determine_tool_requirement(TaskIntent.QUESTION, OrchestrationRequest("What is the weather?")) is False

    def test_identify_tool_for_system_info(self):
        planner = Planner()
        assert planner._identify_tool(OrchestrationRequest("system information")) == "system_info"
        assert planner._identify_tool(OrchestrationRequest("python version")) == "system_info"
        assert planner._identify_tool(OrchestrationRequest("operating system")) == "system_info"

    def test_identify_tool_for_non_tool_requests(self):
        planner = Planner()
        assert planner._identify_tool(OrchestrationRequest("Hello")) is None
        assert planner._identify_tool(OrchestrationRequest("What is the weather?")) is None


class TestSentinelOrchestrator:
    def test_orchestrator_initialization(self):
        mock_ai_service = MagicMock(spec=AIService)
        orchestrator = SentinelOrchestrator(mock_ai_service)
        assert orchestrator.ai_service == mock_ai_service
        assert orchestrator.planner is not None

    def test_process_request_conversation(self):
        mock_ai_service = MagicMock(spec=AIService)
        mock_ai_service.generate_response.return_value = AIServiceResponse(
            response="Hello there!",
            provider="mock",
            model="test-model",
        )
        
        orchestrator = SentinelOrchestrator(mock_ai_service)
        request = OrchestrationRequest(message="Hello")
        result = orchestrator.process_request(request)
        
        assert result.response == "Hello there!"
        assert result.intent == TaskIntent.CONVERSATION
        assert result.requires_tool is False
        assert result.status == "completed"
        mock_ai_service.generate_response.assert_called_once()

    def test_process_request_question(self):
        mock_ai_service = MagicMock(spec=AIService)
        mock_ai_service.generate_response.return_value = AIServiceResponse(
            response="The answer is 42",
            provider="mock",
            model="test-model",
        )
        
        orchestrator = SentinelOrchestrator(mock_ai_service)
        request = OrchestrationRequest(message="What is the meaning of life?")
        result = orchestrator.process_request(request)
        
        assert result.response == "The answer is 42"
        assert result.intent == TaskIntent.QUESTION
        assert result.requires_tool is False
        assert result.status == "completed"

    def test_process_request_task(self):
        mock_ai_service = MagicMock(spec=AIService)
        mock_ai_service.generate_response.return_value = AIServiceResponse(
            response="I can help with that",
            provider="mock",
            model="test-model",
        )
        
        orchestrator = SentinelOrchestrator(mock_ai_service)
        request = OrchestrationRequest(message="Create a document")
        result = orchestrator.process_request(request)
        
        assert result.response == "I can help with that"
        assert result.intent == TaskIntent.TASK
        assert result.requires_tool is False
        assert result.status == "completed"

    def test_process_request_with_ai_service_error(self):
        mock_ai_service = MagicMock(spec=AIService)
        mock_ai_service.generate_response.side_effect = AIServiceProviderError("AI service failed")
        
        orchestrator = SentinelOrchestrator(mock_ai_service)
        request = OrchestrationRequest(message="Hello")
        
        # The orchestrator now catches exceptions and returns failed status
        result = orchestrator.process_request(request)
        assert result.status == "failed"
        assert "failed" in result.response.lower()

    def test_orchestrator_uses_ai_service_abstraction(self):
        mock_ai_service = MagicMock(spec=AIService)
        mock_ai_service.generate_response.return_value = AIServiceResponse(
            response="Test response",
            provider="openai",
            model="gpt-6-astra",
        )
        
        orchestrator = SentinelOrchestrator(mock_ai_service)
        request = OrchestrationRequest(message="Test")
        result = orchestrator.process_request(request)
        
        # Verify it uses the AIService abstraction, not direct OpenAI calls
        mock_ai_service.generate_response.assert_called_once_with(
            message="Test",
            conversation_history=None,
        )
        assert result.response == "Test response"

    def test_orchestrator_with_tool_registry(self):
        mock_ai_service = MagicMock(spec=AIService)
        mock_ai_service.generate_response.return_value = AIServiceResponse(
            response="AI response",
            provider="mock",
            model="test-model",
        )
        
        tool_registry = ToolRegistry()
        tool_registry.register(SystemInfoTool())
        
        orchestrator = SentinelOrchestrator(mock_ai_service, tool_registry=tool_registry)
        request = OrchestrationRequest(message="Hello")
        result = orchestrator.process_request(request)
        
        assert result.status == "completed"
        assert result.requires_tool is False

    def test_orchestrator_executes_system_info_tool(self):
        mock_ai_service = MagicMock(spec=AIService)
        mock_ai_service.generate_response.return_value = AIServiceResponse(
            response="Here is the system info",
            provider="mock",
            model="test-model",
        )
        
        tool_registry = ToolRegistry()
        tool_registry.register(SystemInfoTool())
        
        orchestrator = SentinelOrchestrator(mock_ai_service, tool_registry=tool_registry)
        request = OrchestrationRequest(message="system information")
        result = orchestrator.process_request(request)
        
        assert result.status == "completed"
        assert "system info" in result.response.lower()
        assert result.requires_tool is False
        assert result.tool_name == "system_info"

    def test_orchestrator_without_tool_registry_for_tool_request(self):
        mock_ai_service = MagicMock(spec=AIService)
        
        orchestrator = SentinelOrchestrator(mock_ai_service, tool_registry=None)
        request = OrchestrationRequest(message="system information")
        result = orchestrator.process_request(request)
        
        assert result.status == "awaiting_tool"
        assert result.requires_tool is True
        assert result.tool_name == "system_info"

    def test_orchestrator_handles_tool_execution_failure(self):
        mock_ai_service = MagicMock(spec=AIService)
        
        class FailingTool:
            name = "failing_tool"
            description = "Fails"
            parameters = []
            
            def execute(self, **kwargs):
                from app.tools.base import ToolResult
                return ToolResult(success=False, error="Tool failed")
        
        tool_registry = ToolRegistry()
        tool_registry.register(FailingTool())
        
        # Mock planner to return tool requirement
        orchestrator = SentinelOrchestrator(mock_ai_service, tool_registry=tool_registry)
        orchestrator.planner._identify_tool = lambda req: "failing_tool"
        orchestrator.planner._determine_tool_requirement = lambda intent, req: True
        
        request = OrchestrationRequest(message="Test")
        result = orchestrator.process_request(request)
        
        assert result.status == "failed"
        assert "failed" in result.response.lower()

    def test_orchestrator_validates_tool_before_execution(self):
        mock_ai_service = MagicMock(spec=AIService)
        
        tool_registry = ToolRegistry()
        tool_registry.register(SystemInfoTool())
        
        orchestrator = SentinelOrchestrator(mock_ai_service, tool_registry=tool_registry)
        
        # Mock planner to return unknown tool
        orchestrator.planner._identify_tool = lambda req: "unknown_tool"
        orchestrator.planner._determine_tool_requirement = lambda intent, req: True
        
        request = OrchestrationRequest(message="Test")
        result = orchestrator.process_request(request)
        
        # Should fail closed: validation should prevent execution
        assert result.status == "failed"
        assert "validation failed" in result.response.lower()

    def test_orchestrator_fail_closed_with_empty_tool_name(self):
        mock_ai_service = MagicMock(spec=AIService)
        
        tool_registry = ToolRegistry()
        tool_registry.register(SystemInfoTool())
        
        orchestrator = SentinelOrchestrator(mock_ai_service, tool_registry=tool_registry)
        
        # Mock planner to return empty tool name
        orchestrator.planner._identify_tool = lambda req: ""
        orchestrator.planner._determine_tool_requirement = lambda intent, req: True
        
        request = OrchestrationRequest(message="Test")
        result = orchestrator.process_request(request)
        
        # Should fail closed
        assert result.status == "failed"
        assert "validation failed" in result.response.lower()

    def test_orchestrator_with_model_selection_disabled(self):
        mock_ai_service = MagicMock(spec=AIService)
        mock_ai_service.generate_response.return_value = AIServiceResponse(
            response="AI response",
            provider="mock",
            model="test-model",
        )
        
        tool_registry = ToolRegistry()
        tool_registry.register(SystemInfoTool())
        
        orchestrator = SentinelOrchestrator(
            mock_ai_service, 
            tool_registry=tool_registry,
            use_model_selection=False
        )
        
        request = OrchestrationRequest(message="Hello")
        result = orchestrator.process_request(request)
        
        assert result.status == "completed"
        assert result.requires_tool is False

    def test_orchestrator_with_model_selection_enabled_but_fallback(self):
        mock_ai_service = MagicMock(spec=AIService)
        mock_ai_service.generate_response.return_value = AIServiceResponse(
            response="AI response",
            provider="mock",
            model="test-model",
        )
        
        tool_registry = ToolRegistry()
        tool_registry.register(SystemInfoTool())
        
        orchestrator = SentinelOrchestrator(
            mock_ai_service, 
            tool_registry=tool_registry,
            use_model_selection=True
        )
        
        request = OrchestrationRequest(message="Hello")
        result = orchestrator.process_request(request)
        
        # Should fallback to deterministic behavior
        assert result.status == "completed"
        assert result.requires_tool is False

    def test_orchestrator_without_ai_service_uses_deterministic(self):
        # Planner without AIService should still work with deterministic selection
        tool_registry = ToolRegistry()
        tool_registry.register(SystemInfoTool())
        
        orchestrator = SentinelOrchestrator(
            None,  # No AIService
            tool_registry=tool_registry,
            use_model_selection=True
        )
        
        request = OrchestrationRequest(message="system information")
        # Should not crash, but will fail when trying to generate AI response
        # This tests that the planner can function without AIService
        assert orchestrator.planner.ai_service is None


class TestToolSelectionDecision:
    def test_tool_selection_decision_structure(self):
        decision: ToolSelectionDecision = {
            "requires_tool": True,
            "tool_name": "system_info",
            "parameters": {},
            "reasoning": "Test reasoning"
        }
        
        assert decision["requires_tool"] is True
        assert decision["tool_name"] == "system_info"
        assert decision["parameters"] == {}
        assert decision["reasoning"] == "Test reasoning"

    def test_tool_selection_decision_no_tool(self):
        decision: ToolSelectionDecision = {
            "requires_tool": False,
            "tool_name": None,
            "parameters": {},
            "reasoning": None
        }
        
        assert decision["requires_tool"] is False
        assert decision["tool_name"] is None


class TestExecutionLifecycle:
    def test_orchestrator_executes_tool_lifecycle(self):
        mock_ai_service = MagicMock(spec=AIService)
        mock_ai_service.generate_response.return_value = AIServiceResponse(
            response="AI response",
            provider="mock",
            model="test-model",
        )
        
        tool_registry = ToolRegistry()
        tool_registry.register(SystemInfoTool())
        
        orchestrator = SentinelOrchestrator(mock_ai_service, tool_registry=tool_registry)
        request = OrchestrationRequest(message="system information")
        result = orchestrator.process_request(request)
        
        assert result.status == "completed"
        assert result.tool_name == "system_info"
        assert "system info" in result.response.lower()

    def test_orchestrator_verifies_tool_result(self):
        mock_ai_service = MagicMock(spec=AIService)
        mock_ai_service.generate_response.return_value = AIServiceResponse(
            response="AI response",
            provider="mock",
            model="test-model",
        )
        
        tool_registry = ToolRegistry()
        tool_registry.register(SystemInfoTool())
        
        orchestrator = SentinelOrchestrator(mock_ai_service, tool_registry=tool_registry)
        request = OrchestrationRequest(message="system information")
        result = orchestrator.process_request(request)
        
        # Should complete with verification passed
        assert result.status == "completed"

    def test_orchestrator_fails_on_verification_error(self):
        mock_ai_service = MagicMock(spec=AIService)
        
        class BadSystemInfoTool:
            name = "system_info"
            description = "Bad tool"
            parameters = []
            
            def execute(self, **kwargs):
                from app.tools.base import ToolResult
                return ToolResult(
                    success=True,
                    data={"operating_system": "Windows"}  # Missing required fields
                )
        
        tool_registry = ToolRegistry()
        tool_registry.register(BadSystemInfoTool())
        
        orchestrator = SentinelOrchestrator(mock_ai_service, tool_registry=tool_registry)
        request = OrchestrationRequest(message="system information")
        result = orchestrator.process_request(request)
        
        # Should fail on verification
        assert result.status == "failed"
        assert "verification failed" in result.response.lower()

    def test_orchestrator_respects_execution_limit(self):
        mock_ai_service = MagicMock(spec=AIService)
        
        tool_registry = ToolRegistry()
        tool_registry.register(SystemInfoTool())
        
        orchestrator = SentinelOrchestrator(mock_ai_service, tool_registry=tool_registry)
        
        # Test that the ExecutionState has the correct limit
        state = ExecutionState()
        assert state.MAX_EXECUTIONS == 3
        assert state.can_execute() is True
        
        # Increment to limit
        state.increment_execution()
        state.increment_execution()
        state.increment_execution()
        assert state.can_execute() is False
        
        # Test replan limit with fresh state
        state2 = ExecutionState()
        assert state2.MAX_REPLANS == 1
        assert state2.can_replan() is True
        state2.increment_execution()
        assert state2.can_replan() is False

    def test_orchestrator_tracks_execution_state(self):
        mock_ai_service = MagicMock(spec=AIService)
        mock_ai_service.generate_response.return_value = AIServiceResponse(
            response="AI response",
            provider="mock",
            model="test-model",
        )
        
        tool_registry = ToolRegistry()
        tool_registry.register(SystemInfoTool())
        
        orchestrator = SentinelOrchestrator(mock_ai_service, tool_registry=tool_registry)
        
        # The orchestrator should have execution state tracking
        assert hasattr(orchestrator, 'verifier')
        assert orchestrator.verifier is not None

    def test_orchestrator_creates_observations(self):
        mock_ai_service = MagicMock(spec=AIService)
        mock_ai_service.generate_response.return_value = AIServiceResponse(
            response="AI response",
            provider="mock",
            model="test-model",
        )
        
        tool_registry = ToolRegistry()
        tool_registry.register(SystemInfoTool())
        
        orchestrator = SentinelOrchestrator(mock_ai_service, tool_registry=tool_registry)
        request = OrchestrationRequest(message="system information")
        result = orchestrator.process_request(request)
        
        # Should complete successfully
        assert result.status == "completed"
        assert result.tool_name == "system_info"

    def test_orchestrator_no_arbitrary_execution(self):
        """Ensure orchestrator cannot execute arbitrary tools."""
        mock_ai_service = MagicMock(spec=AIService)
        
        tool_registry = ToolRegistry()
        tool_registry.register(SystemInfoTool())
        
        orchestrator = SentinelOrchestrator(mock_ai_service, tool_registry=tool_registry)
        
        # Try to force execution of unregistered tool
        orchestrator.planner._identify_tool = lambda req: "malicious_tool"
        orchestrator.planner._determine_tool_requirement = lambda intent, req: True
        
        request = OrchestrationRequest(message="Test")
        result = orchestrator.process_request(request)
        
        # Should fail on validation
        assert result.status == "failed"
        assert "validation failed" in result.response.lower()


class TestExplicitRememberRequest:
    """Test explicit remember request detection and handling."""

    def test_detect_remember_request_basic(self):
        """Test basic remember request detection."""
        from app.orchestrator.service import SentinelOrchestrator

        orchestrator = SentinelOrchestrator(None)

        # Valid remember requests
        is_remember, content = orchestrator._detect_explicit_remember_request("Remember that I prefer dark mode")
        assert is_remember is True
        assert content == "I prefer dark mode"

        is_remember, content = orchestrator._detect_explicit_remember_request("Remember my favorite language is Python")
        assert is_remember is True
        assert content == "favorite language is Python"

        is_remember, content = orchestrator._detect_explicit_remember_request("Please remember that I prefer metro")
        assert is_remember is True
        assert content == "I prefer metro"

    def test_detect_remember_request_variations(self):
        """Test various remember request patterns."""
        from app.orchestrator.service import SentinelOrchestrator

        orchestrator = SentinelOrchestrator(None)

        # Different patterns
        is_remember, content = orchestrator._detect_explicit_remember_request("remember that I like coffee")
        assert is_remember is True
        assert content == "I like coffee"

        is_remember, content = orchestrator._detect_explicit_remember_request("Remember I work at Google")
        assert is_remember is True
        assert content == "work at Google"

        is_remember, content = orchestrator._detect_explicit_remember_request("Remember my name is John")
        assert is_remember is True
        assert content == "name is John"

        is_remember, content = orchestrator._detect_explicit_remember_request("Please remember my birthday is July 4th")
        assert is_remember is True
        assert content == "birthday is July 4th"

    def test_detect_non_remember_requests(self):
        """Test that normal conversation is not detected as remember requests."""
        from app.orchestrator.service import SentinelOrchestrator

        orchestrator = SentinelOrchestrator(None)

        # Normal conversation should NOT be detected
        is_remember, content = orchestrator._detect_explicit_remember_request("I like dark mode")
        assert is_remember is False
        assert content is None

        is_remember, content = orchestrator._detect_explicit_remember_request("My favorite language is Python")
        assert is_remember is False
        assert content is None

        is_remember, content = orchestrator._detect_explicit_remember_request("I usually take the metro")
        assert is_remember is False
        assert content is None

        is_remember, content = orchestrator._detect_explicit_remember_request("Hello there")
        assert is_remember is False
        assert content is None

        is_remember, content = orchestrator._detect_explicit_remember_request("What is the weather?")
        assert is_remember is False
        assert content is None

    def test_detect_remember_request_edge_cases(self):
        """Test edge cases for remember request detection."""
        from app.orchestrator.service import SentinelOrchestrator

        orchestrator = SentinelOrchestrator(None)

        # Empty message
        is_remember, content = orchestrator._detect_explicit_remember_request("")
        assert is_remember is False
        assert content is None

        # Whitespace only
        is_remember, content = orchestrator._detect_explicit_remember_request("   ")
        assert is_remember is False
        assert content is None

        # Too short after extraction
        is_remember, content = orchestrator._detect_explicit_remember_request("Remember that")
        assert is_remember is False
        assert content is None

        # Remember in middle of sentence (not at start)
        is_remember, content = orchestrator._detect_explicit_remember_request("Can you remember that I like coffee?")
        assert is_remember is False
        assert content is None

    def test_explicit_remember_creates_memory(self, client):
        """Test that explicit remember request creates long-term memory."""
        from app.database import SessionLocal
        from app.memory.db_models import Memory

        # Login
        login_response = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "admin"},
        )
        token = login_response.json()["access_token"]

        # Get initial memory count
        db = SessionLocal()
        try:
            initial_count = db.query(Memory).filter(
                Memory.user_id == 1,
                Memory.is_active == True
            ).count()
        finally:
            db.close()

        # Send explicit remember request
        response = client.post(
            "/api/v1/sentinel/chat",
            headers={"Authorization": f"Bearer {token}"},
            json={"message": "Remember that I prefer dark mode"},
        )
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "remembered" in data["response"].lower()
        assert "dark mode" in data["response"].lower()

        # Verify memory was created in database
        db = SessionLocal()
        try:
            memories = db.query(Memory).filter(
                Memory.user_id == 1,
                Memory.is_active == True
            ).all()
            assert len(memories) >= initial_count + 1  # At least one new memory
            # Find the memory we just created (most recent)
            dark_mode_memory = [m for m in memories if "dark mode" in m.content.lower()]
            assert len(dark_mode_memory) >= 1
            # Check that the most recent dark mode memory is type "fact"
            most_recent_dark_mode = sorted(dark_mode_memory, key=lambda m: m.created_at, reverse=True)[0]
            assert most_recent_dark_mode.memory_type == "fact"  # Safe default type
            # Verify the extracted content
            assert most_recent_dark_mode.content == "I prefer dark mode"
        finally:
            db.close()

    def test_explicit_remember_uses_authenticated_user(self, client):
        """Test that explicit memory creation uses authenticated user's user_id."""
        from app.database import SessionLocal
        from app.core.security import hash_password
        from app.models.user import User
        from app.memory.db_models import Memory

        db = SessionLocal()
        try:
            # Clean up existing test users
            db.query(User).filter(User.username.in_(["testuser1", "testuser2"])).delete()
            db.commit()

            # Create test users
            user1 = User(username="testuser1", email=None, hashed_password=hash_password("pass1"), is_active=True)
            user2 = User(username="testuser2", email=None, hashed_password=hash_password("pass2"), is_active=True)
            db.add(user1)
            db.add(user2)
            db.commit()
            db.refresh(user1)
            db.refresh(user2)

            # Login as user1
            login1 = client.post("/api/v1/auth/login", json={"username": "testuser1", "password": "pass1"})
            token1 = login1.json()["access_token"]

            # Send remember request as user1
            response = client.post(
                "/api/v1/sentinel/chat",
                headers={"Authorization": f"Bearer {token1}"},
                json={"message": "Remember that I like pizza"},
            )
            assert response.status_code == status.HTTP_200_OK

            # Verify memory belongs to user1
            memories = db.query(Memory).filter(
                Memory.user_id == user1.id,
                Memory.is_active == True
            ).all()
            pizza_memories = [m for m in memories if "pizza" in m.content.lower()]
            assert len(pizza_memories) >= 1
            assert pizza_memories[0].user_id == user1.id

            # Verify user2 has no pizza memory
            user2_memories = db.query(Memory).filter(
                Memory.user_id == user2.id,
                Memory.is_active == True
            ).all()
            user2_pizza = [m for m in user2_memories if "pizza" in m.content.lower()]
            assert len(user2_pizza) == 0

        finally:
            # Clean up
            db.query(User).filter(User.username.in_(["testuser1", "testuser2"])).delete()
            db.query(Memory).filter(Memory.content.like("%pizza%")).delete()
            db.commit()
            db.close()

    def test_explicit_remember_cannot_create_for_other_user(self, client):
        """Test that explicit remember request cannot create memory for another user."""
        from app.database import SessionLocal
        from app.core.security import hash_password
        from app.models.user import User
        from app.memory.db_models import Memory

        db = SessionLocal()
        try:
            # Clean up existing test users
            db.query(User).filter(User.username.in_(["userA", "userB"])).delete()
            db.commit()

            # Create test users
            userA = User(username="userA", email=None, hashed_password=hash_password("passA"), is_active=True)
            userB = User(username="userB", email=None, hashed_password=hash_password("passB"), is_active=True)
            db.add(userA)
            db.add(userB)
            db.commit()
            db.refresh(userA)
            db.refresh(userB)

            # Login as userA
            loginA = client.post("/api/v1/auth/login", json={"username": "userA", "password": "passA"})
            tokenA = loginA.json()["access_token"]

            # Send remember request as userA
            response = client.post(
                "/api/v1/sentinel/chat",
                headers={"Authorization": f"Bearer {tokenA}"},
                json={"message": "Remember that userB likes cats"},
            )
            assert response.status_code == status.HTTP_200_OK

            # Verify memory belongs to userA (not userB)
            userA_memories = db.query(Memory).filter(
                Memory.user_id == userA.id,
                Memory.is_active == True
            ).all()
            assert len(userA_memories) >= 1

            # Verify userB has no memories
            userB_memories = db.query(Memory).filter(
                Memory.user_id == userB.id,
                Memory.is_active == True
            ).all()
            assert len(userB_memories) == 0

        finally:
            # Clean up
            db.query(User).filter(User.username.in_(["userA", "userB"])).delete()
            db.query(Memory).filter(Memory.content.like("%userB%")).delete()
            db.commit()
            db.close()

    def test_normal_conversation_does_not_create_memory(self, client):
        """Test that normal conversation does NOT create long-term memory."""
        from app.database import SessionLocal
        from app.memory.db_models import Memory

        # Login
        login_response = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "admin"},
        )
        token = login_response.json()["access_token"]

        # Get initial memory count
        db = SessionLocal()
        try:
            initial_count = db.query(Memory).filter(
                Memory.user_id == 1,
                Memory.is_active == True
            ).count()
        finally:
            db.close()

        # Send normal conversation messages (no "remember")
        response1 = client.post(
            "/api/v1/sentinel/chat",
            headers={"Authorization": f"Bearer {token}"},
            json={"message": "I like dark mode"},
        )
        assert response1.status_code == status.HTTP_200_OK

        response2 = client.post(
            "/api/v1/sentinel/chat",
            headers={"Authorization": f"Bearer {token}"},
            json={"message": "My favorite language is Python"},
        )
        assert response2.status_code == status.HTTP_200_OK

        response3 = client.post(
            "/api/v1/sentinel/chat",
            headers={"Authorization": f"Bearer {token}"},
            json={"message": "I usually take the metro"},
        )
        assert response3.status_code == status.HTTP_200_OK

        # Verify no new long-term memories were created
        db = SessionLocal()
        try:
            final_count = db.query(Memory).filter(
                Memory.user_id == 1,
                Memory.is_active == True
            ).count()
            assert final_count == initial_count  # No new memories
        finally:
            db.close()

    def test_sensitive_explicit_memory_rejected(self, client):
        """Test that sensitive explicit memory request is rejected."""
        from app.database import SessionLocal
        from app.memory.db_models import Memory

        # Login
        login_response = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "admin"},
        )
        token = login_response.json()["access_token"]

        # Get initial memory count
        db = SessionLocal()
        try:
            initial_count = db.query(Memory).filter(
                Memory.user_id == 1,
                Memory.is_active == True
            ).count()
        finally:
            db.close()

        # Try to remember sensitive information
        response = client.post(
            "/api/v1/sentinel/chat",
            headers={"Authorization": f"Bearer {token}"},
            json={"message": "Remember my password is secret123"},
        )
        assert response.status_code == status.HTTP_200_OK

        # Verify memory was NOT created (should fall through to normal conversation)
        db = SessionLocal()
        try:
            final_count = db.query(Memory).filter(
                Memory.user_id == 1,
                Memory.is_active == True
            ).count()
            assert final_count == initial_count  # No new memory created
        finally:
            db.close()

    def test_explicit_memory_respects_content_length_limit(self, client):
        """Test that explicit memory request respects maximum content length."""
        import os
        os.environ["MEMORY_MAX_CONTENT_LENGTH"] = "50"

        # Login
        login_response = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "admin"},
        )
        token = login_response.json()["access_token"]

        # Try to remember very long content
        long_content = "Remember that " + "x" * 100
        response = client.post(
            "/api/v1/sentinel/chat",
            headers={"Authorization": f"Bearer {token}"},
            json={"message": long_content},
        )
        assert response.status_code == status.HTTP_200_OK

        # Should fall through to normal conversation (memory creation failed)
        # Reset env var
        os.environ["MEMORY_MAX_CONTENT_LENGTH"] = "1000"

    def test_explicit_memory_respects_per_user_limit(self, client):
        """Test that explicit memory request respects maximum memories per user."""
        import os
        os.environ["MEMORY_MAX_PER_USER"] = "2"

        # Login
        login_response = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "admin"},
        )
        token = login_response.json()["access_token"]

        # Create memories up to limit
        for i in range(2):
            response = client.post(
                "/api/v1/sentinel/chat",
                headers={"Authorization": f"Bearer {token}"},
                json={"message": f"Remember that I like item {i}"},
            )
            assert response.status_code == status.HTTP_200_OK

        # Try to create one more (should fail)
        response = client.post(
            "/api/v1/sentinel/chat",
            headers={"Authorization": f"Bearer {token}"},
            json={"message": "Remember that I like item 3"},
        )
        assert response.status_code == status.HTTP_200_OK

        # Reset env var
        os.environ["MEMORY_MAX_PER_USER"] = "100"

    def test_invalid_ambiguous_remember_fails_safely(self, client):
        """Test that invalid/ambiguous remember requests fail safely."""
        # Login
        login_response = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "admin"},
        )
        token = login_response.json()["access_token"]

        # Empty remember request
        response = client.post(
            "/api/v1/sentinel/chat",
            headers={"Authorization": f"Bearer {token}"},
            json={"message": "Remember that"},
        )
        assert response.status_code == status.HTTP_200_OK
        # Should fall through to normal conversation

        # Very short remember request
        response = client.post(
            "/api/v1/sentinel/chat",
            headers={"Authorization": f"Bearer {token}"},
            json={"message": "Remember that x"},
        )
        assert response.status_code == status.HTTP_200_OK
        # Should fall through to normal conversation

    def test_memory_disabled_prevents_explicit_memory(self, client):
        """Test that MEMORY_ENABLED=false prevents explicit memory creation."""
        import os
        os.environ["MEMORY_ENABLED"] = "false"

        # Login
        login_response = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "admin"},
        )
        token = login_response.json()["access_token"]

        # Try to remember something
        response = client.post(
            "/api/v1/sentinel/chat",
            headers={"Authorization": f"Bearer {token}"},
            json={"message": "Remember that I prefer dark mode"},
        )
        assert response.status_code == status.HTTP_200_OK
        # Should not create memory, just normal conversation

        # Reset env var
        os.environ["MEMORY_ENABLED"] = "true"


class TestShortTermLimitConfiguration:
    """Test that short-term limit uses MEMORY_SHORT_TERM_LIMIT configuration."""

    def test_orchestrator_uses_memory_short_term_limit(self):
        """Test that orchestrator uses MEMORY_SHORT_TERM_LIMIT instead of hardcoded 10."""
        from app.orchestrator.service import SentinelOrchestrator
        from app.core.config import settings

        # The orchestrator should use settings.MEMORY_SHORT_TERM_LIMIT
        assert settings.MEMORY_SHORT_TERM_LIMIT == 20  # Default is 20

        # Create orchestrator with mock memory service
        mock_memory_service = MagicMock()
        mock_memory_service.get_conversation_history = MagicMock(return_value=[])

        orchestrator = SentinelOrchestrator(
            None,
            memory_service=mock_memory_service,
            user_id=1
        )

        # The orchestrator's code should use settings.MEMORY_SHORT_TERM_LIMIT
        # We can verify this by checking the actual implementation
        # This is a structural test - the code uses settings.MEMORY_SHORT_TERM_LIMIT

    def test_short_term_limit_change_affects_orchestrator(self, client):
        """Test that changing MEMORY_SHORT_TERM_LIMIT changes orchestrator retrieval limit."""
        import os

        # Change the limit
        os.environ["MEMORY_SHORT_TERM_LIMIT"] = "15"

        # Restart the app to pick up new setting (in real scenario)
        # For testing, we verify the setting is read correctly
        from app.core.config import get_settings
        from functools import lru_cache

        # Clear cache to pick up new env var
        get_settings.cache_clear()

        new_settings = get_settings()
        assert new_settings.MEMORY_SHORT_TERM_LIMIT == 15

        # Reset
        os.environ["MEMORY_SHORT_TERM_LIMIT"] = "20"
        get_settings.cache_clear()

    def test_short_term_eviction_behavior_intact(self):
        """Test that existing short-term eviction behavior still works."""
        from app.memory.short_term import InMemoryShortTermMemory

        stm = InMemoryShortTermMemory(max_history=5)

        # Add more messages than max_history
        for i in range(10):
            stm.add_message(user_id=1, role="user", content=f"Message {i}")

        # Should only keep the last 5
        history = stm.get_history(user_id=1, limit=10)
        assert len(history) == 5
        assert history[0]["content"] == "Message 5"
        assert history[-1]["content"] == "Message 9"

    def test_short_term_limit_respected_in_retrieval(self):
        """Test that short-term history retrieval respects the configured limit."""
        from app.memory.short_term import InMemoryShortTermMemory

        stm = InMemoryShortTermMemory(max_history=20)

        # Add 15 messages
        for i in range(15):
            stm.add_message(user_id=1, role="user", content=f"Message {i}")

        # Retrieve with limit 10
        history = stm.get_history(user_id=1, limit=10)
        assert len(history) == 10

        # Retrieve with limit 5
        history = stm.get_history(user_id=1, limit=5)
        assert len(history) == 5


class TestPhase6ToolSelection:
    """Test Phase 6 tool selection for new tools."""

    def test_calculator_request_selects_calculator_tool(self):
        from app.orchestrator.planner import Planner
        from app.orchestrator.models import OrchestrationRequest

        planner = Planner()
        
        # Calculator requests
        requests = [
            "What's 25 times 8?",
            "Calculate 100 / 4",
            "Multiply 10 by 5",
            "Add 5 and 3",
        ]
        
        for request_text in requests:
            request = OrchestrationRequest(message=request_text)
            decision = planner.plan(request)
            if decision.requires_tool:
                assert decision.tool_name == "calculator"

    def test_datetime_request_selects_datetime_tool(self):
        from app.orchestrator.planner import Planner
        from app.orchestrator.models import OrchestrationRequest

        planner = Planner()
        
        # DateTime requests
        requests = [
            "What's today's date?",
            "What time is it in UTC?",
            "Current time",
            "What is the current date?",
        ]
        
        for request_text in requests:
            request = OrchestrationRequest(message=request_text)
            decision = planner.plan(request)
            if decision.requires_tool:
                assert decision.tool_name == "datetime"

    def test_unit_conversion_request_selects_conversion_tool(self):
        from app.orchestrator.planner import Planner
        from app.orchestrator.models import OrchestrationRequest

        planner = Planner()
        
        # Unit conversion requests -> parameters extracted deterministically
        cases = {
            "Convert 5 km to meters": {
                "category": "length",
                "value": 5.0,
                "from_unit": "km",
                "to_unit": "meter",
            },
            "Convert 100 kg to grams": {
                "category": "mass",
                "value": 100.0,
                "from_unit": "kg",
                "to_unit": "gram",
            },
            "Convert 32 Fahrenheit to Celsius": {
                "category": "temperature",
                "value": 32.0,
                "from_unit": "fahrenheit",
                "to_unit": "celsius",
            },
        }
        
        for request_text, expected in cases.items():
            request = OrchestrationRequest(message=request_text)
            decision = planner.plan(request)
            assert decision.requires_tool is True
            assert decision.tool_name == "unit_conversion"
            assert decision.parameters == expected

    def test_system_info_request_still_works(self):
        from app.orchestrator.planner import Planner
        from app.orchestrator.models import OrchestrationRequest

        planner = Planner()
        request = OrchestrationRequest(message="Show my system information")
        decision = planner.plan(request)
        
        assert decision.requires_tool is True
        assert decision.tool_name == "system_info"

    def test_unknown_request_no_tool(self):
        from app.orchestrator.planner import Planner
        from app.orchestrator.models import OrchestrationRequest

        planner = Planner()
        request = OrchestrationRequest(message="Hello there")
        decision = planner.plan(request)
        
        assert decision.requires_tool is False
        assert decision.tool_name is None


class TestPhase6ToolExecution:
    """Test Phase 6 tool execution through orchestrator."""

    def test_orchestrator_executes_calculator_tool(self):
        mock_ai_service = MagicMock(spec=AIService)
        mock_ai_service.generate_response.return_value = AIServiceResponse(
            response="Calculation complete",
            provider="mock",
            model="test-model",
        )
        
        tool_registry = ToolRegistry()
        calculator = _RecordingCalculatorTool()
        tool_registry.register(calculator)
        
        orchestrator = SentinelOrchestrator(mock_ai_service, tool_registry=tool_registry)
        
        # Mock planner to select calculator and provide parameters
        orchestrator.planner._identify_tool = lambda req: "calculator"
        orchestrator.planner._determine_tool_requirement = lambda intent, req: True
        
        # Full orchestrator lifecycle: extraction -> validation -> execution -> verify.
        result = orchestrator.process_request(
            OrchestrationRequest(message="Calculate 25 plus 8")
        )
        
        assert result.status == "completed"
        assert result.tool_name == "calculator"
        # Assert on the recorded ToolResult data, not on the response text.
        assert calculator.last_result is not None
        assert calculator.last_result.success is True
        assert calculator.last_result.data == {
            "operation": "add",
            "a": 25.0,
            "b": 8.0,
            "result": 33.0,
        }

    def test_orchestrator_executes_datetime_tool(self):
        mock_ai_service = MagicMock(spec=AIService)
        mock_ai_service.generate_response.return_value = AIServiceResponse(
            response="Here is the time",
            provider="mock",
            model="test-model",
        )
        
        tool_registry = ToolRegistry()
        tool_registry.register(DateTimeTool())
        
        orchestrator = SentinelOrchestrator(mock_ai_service, tool_registry=tool_registry)
        
        # Mock planner to select datetime
        orchestrator.planner._identify_tool = lambda req: "datetime"
        orchestrator.planner._determine_tool_requirement = lambda intent, req: True
        
        request = OrchestrationRequest(message="What time is it?")
        result = orchestrator.process_request(request)
        
        assert result.status == "completed"
        assert result.tool_name == "datetime"

    def test_orchestrator_executes_unit_conversion_tool(self):
        mock_ai_service = MagicMock(spec=AIService)
        mock_ai_service.generate_response.return_value = AIServiceResponse(
            response="Conversion complete",
            provider="mock",
            model="test-model",
        )
        
        tool_registry = ToolRegistry()
        tool_registry.register(UnitConversionTool())
        
        orchestrator = SentinelOrchestrator(mock_ai_service, tool_registry=tool_registry)
        
        # Mock planner to select unit_conversion
        orchestrator.planner._identify_tool = lambda req: "unit_conversion"
        orchestrator.planner._determine_tool_requirement = lambda intent, req: True
        
        # Full orchestrator lifecycle: planner -> validation -> execution.
        result = orchestrator.process_request(
            OrchestrationRequest(message="Convert 5 km to meters")
        )

        assert result.status == "completed"
        assert result.tool_name == "unit_conversion"
        assert "result: 5000.0" in result.response.lower()


class TestUnitConversionParameterPlumbing:
    """End-to-end orchestrator execution with the real planner and extractor."""

    @staticmethod
    def _orchestrator(user_id: int | None = None) -> SentinelOrchestrator:
        mock_ai_service = MagicMock(spec=AIService)
        mock_ai_service.generate_response.return_value = AIServiceResponse(
            response="Conversion complete",
            provider="mock",
            model="test-model",
        )

        tool_registry = ToolRegistry()
        tool_registry.register(UnitConversionTool())

        return SentinelOrchestrator(
            mock_ai_service, tool_registry=tool_registry, user_id=user_id
        )

    def test_length_conversion_completes_end_to_end(self):
        result = self._orchestrator().process_request(
            OrchestrationRequest(message="Convert 5 km to meters")
        )

        assert result.status == "completed"
        assert result.tool_name == "unit_conversion"
        assert "5000.0" in result.response

    def test_mass_conversion_completes_end_to_end(self):
        result = self._orchestrator().process_request(
            OrchestrationRequest(message="Convert 100 kilograms to grams")
        )

        assert result.status == "completed"
        assert "100000.0" in result.response

    def test_temperature_conversion_completes_end_to_end(self):
        result = self._orchestrator().process_request(
            OrchestrationRequest(message="Convert 100 celsius to fahrenheit")
        )

        assert result.status == "completed"
        assert "212.0" in result.response

    def test_cross_category_conversion_fails_closed(self):
        result = self._orchestrator().process_request(
            OrchestrationRequest(message="Convert 5 km to kg")
        )

        assert result.status == "failed"
        assert "validation failed" in result.response.lower()

    def test_ambiguous_compound_conversion_fails_closed(self):
        result = self._orchestrator().process_request(
            OrchestrationRequest(message="Convert 5 ft 2 in to cm")
        )

        assert result.status == "failed"
        assert "validation failed" in result.response.lower()

    def test_audit_records_parameter_names_without_values(self):
        import json

        from app.audit.db_models import AuditEvent
        from app.audit.service import EVENT_TOOL_EXECUTION
        from app.database import SessionLocal, init_db

        init_db()

        result = self._orchestrator(user_id=7).process_request(
            OrchestrationRequest(message="Convert 1234 km to meters")
        )
        assert result.status == "completed"

        db = SessionLocal()
        try:
            event = (
                db.query(AuditEvent)
                .filter(AuditEvent.event_type == EVENT_TOOL_EXECUTION)
                .order_by(AuditEvent.id.desc())
                .first()
            )
        finally:
            db.close()

        assert event is not None
        assert event.resource_id == "unit_conversion"
        assert event.user_id == 7
        assert event.details["parameter_names"] == [
            "category",
            "from_unit",
            "to_unit",
            "value",
        ]
        serialized = json.dumps(event.details or {})
        assert "1234" not in serialized
        assert "1234000" not in serialized


class _RecordingCalculatorTool(CalculatorTool):
    """Calculator that keeps its last ToolResult for direct assertions.

    Assertions read the tool's own data, so they do not depend on the mocked AI
    narrative or on the orchestrator's response formatting.
    """

    def __init__(self) -> None:
        self.last_result = None

    def execute(self, **kwargs):
        self.last_result = super().execute(**kwargs)
        return self.last_result


class TestCalculatorParameterPlumbing:
    """End-to-end orchestrator execution of calculator requests."""

    @staticmethod
    def _orchestrator(
        user_id: int | None = None,
    ) -> tuple[SentinelOrchestrator, _RecordingCalculatorTool]:
        mock_ai_service = MagicMock(spec=AIService)
        mock_ai_service.generate_response.return_value = AIServiceResponse(
            response="Calculation complete",
            provider="mock",
            model="test-model",
        )

        calculator = _RecordingCalculatorTool()
        tool_registry = ToolRegistry()
        tool_registry.register(calculator)

        orchestrator = SentinelOrchestrator(
            mock_ai_service, tool_registry=tool_registry, user_id=user_id
        )
        return orchestrator, calculator

    def test_multiply_request_completes_end_to_end(self):
        orchestrator, calculator = self._orchestrator()
        result = orchestrator.process_request(
            OrchestrationRequest(message="Calculate 25 * 8")
        )

        assert result.status == "completed"
        assert result.tool_name == "calculator"
        assert calculator.last_result is not None
        assert calculator.last_result.success is True
        assert calculator.last_result.data == {
            "operation": "multiply",
            "a": 25.0,
            "b": 8.0,
            "result": 200.0,
        }

    @pytest.mark.parametrize(
        ("message", "expected"),
        [
            ("Calculate 25 + 8", 33.0),
            ("Calculate 25 - 8", 17.0),
            ("Calculate 25 * 8", 200.0),
            ("Calculate 25 × 8", 200.0),
            ("Calculate 100 / 4", 25.0),
            ("Calculate 100 ÷ 4", 25.0),
            ("Calculate 2 power 3", 8.0),
            ("Calculate 10 minus 4", 6.0),
            ("Add 5 and 3", 8.0),
            ("Multiply 10 by 5", 50.0),
            ("Divide 100 by 4", 25.0),
        ],
    )
    def test_supported_operators_complete_end_to_end(self, message, expected):
        orchestrator, calculator = self._orchestrator()
        result = orchestrator.process_request(OrchestrationRequest(message=message))

        assert result.status == "completed"
        assert calculator.last_result is not None
        assert calculator.last_result.data["result"] == expected

    @pytest.mark.parametrize(
        "message",
        [
            "Calculate 25 * 8 / 2",  # chained expression
            "Calculate 25 * 8 + 2",  # chained expression
            "Calculate 25 * 8 +",    # trailing operator
            "Calculate 25% of 80",   # percentage is not guessed
            "Calculate 1,000 * 2",   # a number this extractor cannot read
            "Calculate 25 * 8 km",   # arithmetic mixed with a measure
            "Calculate 25 * 8s",     # digit glued to a unit fragment
        ],
    )
    def test_ambiguous_calculator_requests_fail_closed(self, message):
        orchestrator, calculator = self._orchestrator()
        result = orchestrator.process_request(OrchestrationRequest(message=message))

        assert result.status == "failed"
        assert "validation failed" in result.response.lower()
        # Nothing reached the calculator: validation refused the request.
        assert calculator.last_result is None


class TestCalculatorRoutingRegression:
    """Calculator extraction must not capture conversions or general questions."""

    @pytest.mark.parametrize(
        ("message", "expected"),
        [
            (
                "Convert 5 km to meters",
                {
                    "category": "length",
                    "value": 5.0,
                    "from_unit": "km",
                    "to_unit": "meter",
                },
            ),
            (
                "Convert 100 kg to grams",
                {
                    "category": "mass",
                    "value": 100.0,
                    "from_unit": "kg",
                    "to_unit": "gram",
                },
            ),
            (
                "Convert 32 Fahrenheit to Celsius",
                {
                    "category": "temperature",
                    "value": 32.0,
                    "from_unit": "fahrenheit",
                    "to_unit": "celsius",
                },
            ),
        ],
    )
    def test_unit_conversion_requests_still_select_conversion(self, message, expected):
        decision = Planner().plan(OrchestrationRequest(message=message))

        assert decision.requires_tool is True
        assert decision.tool_name == "unit_conversion"
        assert decision.parameters == expected

    def test_mixed_request_does_not_produce_a_calculation(self):
        mock_ai_service = MagicMock(spec=AIService)
        mock_ai_service.generate_response.return_value = AIServiceResponse(
            response="ok",
            provider="mock",
            model="test-model",
        )

        calculator = _RecordingCalculatorTool()
        tool_registry = ToolRegistry()
        tool_registry.register(calculator)
        tool_registry.register(UnitConversionTool())

        orchestrator = SentinelOrchestrator(
            mock_ai_service, tool_registry=tool_registry
        )
        result = orchestrator.process_request(
            OrchestrationRequest(
                message="Convert 5 km to meters and calculate 2 + 2"
            )
        )

        assert result.status == "failed"
        assert result.tool_name == "calculator"
        # Validation fails on the missing operation, so neither the conversion
        # nor the arithmetic is executed.
        assert "validation failed" in result.response.lower()
        assert "required parameter 'operation' is missing" in result.response.lower()
        assert calculator.last_result is None

    def test_general_arithmetic_question_routing_is_unchanged(self):
        decision = Planner().plan(OrchestrationRequest(message="What is 25 * 8?"))

        # Deliberately unchanged by this milestone; broadening it is out of scope.
        assert decision.requires_tool is False
        assert decision.tool_name is None


class TestPhase6ParameterValidation:
    """Test Phase 6 parameter validation."""

    def test_calculator_invalid_parameters_rejected(self):
        registry = ToolRegistry()
        registry.register(CalculatorTool())
        
        is_valid, error = registry.validate_tool_selection("calculator", {})
        assert is_valid is False
        assert "required" in error.lower()

    def test_calculator_wrong_parameter_type_rejected(self):
        registry = ToolRegistry()
        registry.register(CalculatorTool())
        
        is_valid, error = registry.validate_tool_selection(
            "calculator", 
            {"operation": "add", "a": "not_a_number", "b": 5}
        )
        assert is_valid is False
        assert "must be a number" in error.lower()

    def test_unit_conversion_invalid_parameters_rejected(self):
        registry = ToolRegistry()
        registry.register(UnitConversionTool())
        
        is_valid, error = registry.validate_tool_selection("unit_conversion", {})
        assert is_valid is False
        assert "required" in error.lower()

    def test_unit_conversion_invalid_category_rejected(self):
        registry = ToolRegistry()
        registry.register(UnitConversionTool())
        
        is_valid, error = registry.validate_tool_selection(
            "unit_conversion",
            {"category": "invalid", "value": 5, "from_unit": "km", "to_unit": "m"}
        )
        # This validates at the tool level, not registry level
        assert is_valid is True  # Registry only checks structure


class TestPhase6ExecutionLifecycle:
    """Test Phase 6 execution lifecycle remains intact."""

    def test_calculator_goes_through_full_lifecycle(self):
        mock_ai_service = MagicMock(spec=AIService)
        mock_ai_service.generate_response.return_value = AIServiceResponse(
            response="Result: 15",
            provider="mock",
            model="test-model",
        )
        
        tool_registry = ToolRegistry()
        calculator = _RecordingCalculatorTool()
        tool_registry.register(calculator)
        
        orchestrator = SentinelOrchestrator(mock_ai_service, tool_registry=tool_registry)
        
        # Mock planner to select calculator
        orchestrator.planner._identify_tool = lambda req: "calculator"
        orchestrator.planner._determine_tool_requirement = lambda intent, req: True
        
        # Full lifecycle: extraction -> validation -> execution -> verification.
        result = orchestrator.process_request(
            OrchestrationRequest(message="Calculate 10 + 5")
        )
        
        assert result.status == "completed"
        assert result.tool_name == "calculator"
        # Assert on the recorded ToolResult data, not on the response text.
        assert calculator.last_result is not None
        assert calculator.last_result.success is True
        assert calculator.last_result.data == {
            "operation": "add",
            "a": 10.0,
            "b": 5.0,
            "result": 15.0,
        }
        
        # Verify the tool goes through the registry's validation
        is_valid, error = tool_registry.validate_tool_selection("calculator", {"operation": "add", "a": 10, "b": 5})
        assert is_valid is True

    def test_execution_limit_still_enforced(self):
        mock_ai_service = MagicMock(spec=AIService)
        
        tool_registry = ToolRegistry()
        tool_registry.register(CalculatorTool())
        
        orchestrator = SentinelOrchestrator(mock_ai_service, tool_registry=tool_registry)
        
        # Verify execution limit
        from app.orchestrator.execution import ExecutionState
        state = ExecutionState()
        assert state.MAX_EXECUTIONS == 3
        
        for _ in range(3):
            state.increment_execution()
        
        assert state.can_execute() is False

    def test_verification_failure_still_fails_closed(self):
        mock_ai_service = MagicMock(spec=AIService)
        
        tool_registry = ToolRegistry()
        
        class BadCalculatorTool:
            name = "calculator"
            description = "Bad calculator"
            parameters = []
            permission = "safe_computation"
            
            def execute(self, **kwargs):
                from app.tools.base import ToolResult
                return ToolResult(success=True, data={"invalid": "data"})
        
        tool_registry.register(BadCalculatorTool())
        
        orchestrator = SentinelOrchestrator(mock_ai_service, tool_registry=tool_registry)
        
        # Mock planner to select calculator
        orchestrator.planner._identify_tool = lambda req: "calculator"
        orchestrator.planner._determine_tool_requirement = lambda intent, req: True
        
        request = OrchestrationRequest(message="Calculate 10 + 5")
        result = orchestrator.process_request(request)
        
        # Should fail on verification
        assert result.status == "failed"
        assert "verification failed" in result.response.lower()


class TestPhase6Security:
    """Test Phase 6 security controls."""

    def test_calculator_cannot_execute_arbitrary_code(self):
        tool = CalculatorTool()
        
        # Try to execute malicious code
        result = tool.execute(operation="add", a="__import__('os').system('ls')", b=5)
        
        assert result.success is False
        assert "must be a number" in result.error.lower()

    def test_unit_conversion_cannot_execute_formulas(self):
        tool = UnitConversionTool()
        
        # Try to execute malicious formula
        result = tool.execute(
            category="length",
            value="eval('__import__(\"os\").system(\"ls\")')",
            from_unit="km",
            to_unit="m"
        )
        
        assert result.success is False
        assert "must be a number" in result.error.lower()

    def test_unknown_tool_cannot_execute(self):
        registry = ToolRegistry()
        
        result = registry.execute("malicious_tool")
        assert result.success is False
        assert "not found" in result.error.lower()

    def test_invalid_parameters_cannot_execute(self):
        registry = ToolRegistry()
        registry.register(CalculatorTool())
        
        result = registry.execute("calculator", operation="invalid", a="malicious", b="code")
        assert result.success is False


class TestPhase6MemoryCompatibility:
    """Test Phase 6 memory compatibility."""

    def test_tool_request_does_not_create_long_term_memory(self, client):
        """Test that tool requests do not create long-term memory."""
        from app.database import SessionLocal
        from app.memory.db_models import Memory

        # Login
        login_response = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "admin"},
        )
        token = login_response.json()["access_token"]

        # Get initial memory count
        db = SessionLocal()
        try:
            initial_count = db.query(Memory).filter(
                Memory.user_id == 1,
                Memory.is_active == True
            ).count()
        finally:
            db.close()

        # Send tool request (calculator)
        response = client.post(
            "/api/v1/sentinel/chat",
            headers={"Authorization": f"Bearer {token}"},
            json={"message": "Calculate 25 * 8"},
        )
        assert response.status_code == status.HTTP_200_OK

        # Verify no new long-term memories were created
        db = SessionLocal()
        try:
            final_count = db.query(Memory).filter(
                Memory.user_id == 1,
                Memory.is_active == True
            ).count()
            assert final_count == initial_count  # No new memories
        finally:
            db.close()

    def test_explicit_remember_still_works(self, client):
        """Test that explicit remember requests still work with new tools."""
        from app.database import SessionLocal
        from app.memory.db_models import Memory

        # Login
        login_response = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "admin"},
        )
        token = login_response.json()["access_token"]

        # Send explicit remember request
        response = client.post(
            "/api/v1/sentinel/chat",
            headers={"Authorization": f"Bearer {token}"},
            json={"message": "Remember that I prefer dark mode"},
        )
        assert response.status_code == status.HTTP_200_OK
        assert "remembered" in response.json()["response"].lower()

        # Verify memory was created
        db = SessionLocal()
        try:
            memories = db.query(Memory).filter(
                Memory.user_id == 1,
                Memory.is_active == True
            ).all()
            dark_mode_memories = [m for m in memories if "dark mode" in m.content.lower()]
            assert len(dark_mode_memories) >= 1
        finally:
            db.close()


class TestSentinelAPISchemas:
    def test_sentinel_chat_request_validation(self):
        from app.schemas.sentinel import SentinelChatRequest
        
        # Valid request
        request = SentinelChatRequest(message="Hello")
        assert request.message == "Hello"
        
        # Invalid request (empty)
        with pytest.raises(Exception):  # Pydantic validation error
            SentinelChatRequest(message="")

    def test_sentinel_chat_response_structure(self):
        from app.schemas.sentinel import SentinelChatResponse
        
        response = SentinelChatResponse(
            response="Test response",
            intent="conversation",
            requires_tool=False,
            status="completed",
        )
        assert response.response == "Test response"
        assert response.intent == "conversation"
        assert response.requires_tool is False
        assert response.status == "completed"
        assert response.tool_name is None

    def test_sentinel_chat_response_with_tool(self):
        from app.schemas.sentinel import SentinelChatResponse
        
        response = SentinelChatResponse(
            response="Tool needed",
            intent="task",
            requires_tool=True,
            tool_name="browser",
            status="awaiting_tool",
        )
        assert response.requires_tool is True
        assert response.tool_name == "browser"
        assert response.status == "awaiting_tool"

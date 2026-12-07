import json

from app.ai.service import AIService
from app.orchestrator.models import OrchestrationDecision, OrchestrationRequest, TaskIntent
from app.orchestrator.parameter_extraction import extract_tool_parameters
from app.orchestrator.tool_selection import ToolSelectionDecision, ToolSelectionError, ToolValidationError


class Planner:
    """Determines how to handle user requests based on intent classification and model-assisted tool selection."""

    def __init__(self, ai_service: AIService | None = None, use_model_selection: bool = False):
        self.ai_service = ai_service
        self.use_model_selection = use_model_selection

    def plan(self, request: OrchestrationRequest) -> OrchestrationDecision:
        """Analyze the request and determine the best approach."""
        intent = self._classify_intent(request)
        
        # Try model-assisted tool selection if enabled and AIService is available
        if self.use_model_selection and self.ai_service:
            try:
                tool_selection = self._get_model_tool_selection(request, intent)
                if tool_selection and tool_selection.get("requires_tool"):
                    tool_name = tool_selection.get("tool_name")
                    parameters = tool_selection.get("parameters") or {}
                    if not parameters:
                        parameters = extract_tool_parameters(tool_name, request.message)
                    return OrchestrationDecision(
                        intent=intent,
                        requires_tool=True,
                        tool_name=tool_name,
                        reasoning=tool_selection.get("reasoning", "Model-assisted tool selection"),
                        parameters=parameters,
                    )
            except (ToolSelectionError, json.JSONDecodeError, ValueError):
                # Fail closed: if model selection fails, fall back to no tool
                pass
        
        # Fallback to deterministic tool detection
        requires_tool = self._determine_tool_requirement(intent, request)
        
        if requires_tool:
            tool_name = self._identify_tool(request)
            return OrchestrationDecision(
                intent=intent,
                requires_tool=True,
                tool_name=tool_name,
                reasoning="Deterministic tool selection",
                # Deterministic extraction only; ambiguous or unsupported input
                # yields {} so the orchestrator's validation fails closed.
                parameters=extract_tool_parameters(tool_name, request.message),
            )
        
        return OrchestrationDecision(
            intent=intent,
            requires_tool=False,
            reasoning="Request can be handled directly by AI",
        )

    def _get_model_tool_selection(self, request: OrchestrationRequest, intent: TaskIntent) -> ToolSelectionDecision | None:
        """Get tool selection decision from AI model."""
        if not self.ai_service:
            return None
        
        # For this phase, we use deterministic approach as the primary method
        # Model-assisted selection infrastructure is in place but not yet active
        # This maintains backward compatibility and test reliability
        return None

    def _classify_intent(self, request: OrchestrationRequest) -> TaskIntent:
        """Classify the intent of the user request."""
        message = request.message.lower()
        
        # System info requests are classified as questions
        system_info_keywords = [
            "system information",
            "system info",
            "what os",
            "what operating system",
            "which os",
            "which operating system",
            "operating system",
            "python version",
            "how many cpu",
            "cpu count",
            "cpu cores",
            "processor info",
            "machine info",
        ]
        
        if any(keyword in message for keyword in system_info_keywords):
            return TaskIntent.QUESTION
        
        # Calculator and computation requests
        calculator_keywords = [
            "calculate",
            "multiply",
            "divide",
            "add",
            "subtract",
            "power",
            "percentage",
            "times",
            "plus",
            "minus",
            "what's",
            "whats",
            "what is",
        ]
        
        if any(keyword in message for keyword in calculator_keywords):
            return TaskIntent.QUESTION
        
        # DateTime requests
        datetime_keywords = [
            "what time",
            "what date",
            "current time",
            "current date",
            "today's date",
            "today date",
            "what day",
            "what month",
            "what year",
            "datetime",
            "date time",
        ]
        
        if any(keyword in message for keyword in datetime_keywords):
            return TaskIntent.QUESTION
        
        # Unit conversion requests
        conversion_keywords = [
            "convert",
            "conversion",
            "to meters",
            "to kilometers",
            "to miles",
            "to feet",
            "to inches",
            "to kilograms",
            "to grams",
            "to pounds",
            "to celsius",
            "to fahrenheit",
            "to kelvin",
            "in meters",
            "in kilometers",
            "in miles",
            "in feet",
            "in inches",
            "in kilograms",
            "in grams",
            "in pounds",
            "in celsius",
            "in fahrenheit",
            "in kelvin",
        ]
        
        if any(keyword in message for keyword in conversion_keywords):
            return TaskIntent.QUESTION
        
        # Task indicators (highest priority)
        task_words = ["create", "write", "generate", "build", "make", "search", "find", "open", "close", "run", "execute", "analyze"]
        if any(word in message.split() for word in task_words):
            return TaskIntent.TASK
        
        # Question indicators (but exclude greetings)
        question_words = ["what", "why", "when", "where", "who", "which", "can", "could", "would", "should"]
        greeting_words = ["hello", "hi", "hey", "good morning", "good afternoon", "good evening"]
        
        is_greeting = any(greeting in message for greeting in greeting_words)
        has_question_word = any(word in message.split() for word in question_words)
        has_question_mark = "?" in message
        
        if not is_greeting and has_question_word and has_question_mark:
            return TaskIntent.QUESTION
        
        # Default to conversation
        return TaskIntent.CONVERSATION

    def _determine_tool_requirement(self, intent: TaskIntent, request: OrchestrationRequest) -> bool:
        """Determine if the request requires a tool."""
        message = request.message.lower()
        
        # System info tool indicators
        system_info_keywords = [
            "system information",
            "system info",
            "what os",
            "what operating system",
            "which os",
            "which operating system",
            "operating system",
            "python version",
            "how many cpu",
            "cpu count",
            "cpu cores",
            "processor info",
            "machine info",
        ]
        
        if any(keyword in message for keyword in system_info_keywords):
            return True
        
        # Calculator tool indicators
        calculator_keywords = [
            "calculate",
            "multiply",
            "divide",
            "add",
            "subtract",
            "power",
            "percentage",
            "times",
            "plus",
            "minus",
        ]
        
        if any(keyword in message for keyword in calculator_keywords):
            return True
        
        # DateTime tool indicators
        datetime_keywords = [
            "what time",
            "what date",
            "current time",
            "current date",
            "today's date",
            "today date",
            "what day",
            "what month",
            "what year",
        ]
        
        if any(keyword in message for keyword in datetime_keywords):
            return True
        
        # Unit conversion tool indicators
        conversion_keywords = [
            "convert",
            "conversion",
            "to meters",
            "to kilometers",
            "to miles",
            "to feet",
            "to inches",
            "to kilograms",
            "to grams",
            "to pounds",
            "to celsius",
            "to fahrenheit",
            "to kelvin",
        ]
        
        if any(keyword in message for keyword in conversion_keywords):
            return True
        
        return False

    def _identify_tool(self, request: OrchestrationRequest) -> str | None:
        """Identify which tool would be needed."""
        message = request.message.lower()
        
        # System info tool mapping
        system_info_keywords = [
            "system information",
            "system info",
            "what os",
            "what operating system",
            "which os",
            "which operating system",
            "operating system",
            "python version",
            "how many cpu",
            "cpu count",
            "cpu cores",
            "processor info",
            "machine info",
        ]
        
        if any(keyword in message for keyword in system_info_keywords):
            return "system_info"
        
        # Calculator tool mapping
        calculator_keywords = [
            "calculate",
            "multiply",
            "divide",
            "add",
            "subtract",
            "power",
            "percentage",
            "times",
            "plus",
            "minus",
        ]
        
        if any(keyword in message for keyword in calculator_keywords):
            return "calculator"
        
        # DateTime tool mapping
        datetime_keywords = [
            "what time",
            "what date",
            "current time",
            "current date",
            "today's date",
            "today date",
            "what day",
            "what month",
            "what year",
        ]
        
        if any(keyword in message for keyword in datetime_keywords):
            return "datetime"
        
        # Unit conversion tool mapping
        conversion_keywords = [
            "convert",
            "conversion",
            "to meters",
            "to kilometers",
            "to miles",
            "to feet",
            "to inches",
            "to kilograms",
            "to grams",
            "to pounds",
            "to celsius",
            "to fahrenheit",
            "to kelvin",
        ]
        
        if any(keyword in message for keyword in conversion_keywords):
            return "unit_conversion"
        
        return None

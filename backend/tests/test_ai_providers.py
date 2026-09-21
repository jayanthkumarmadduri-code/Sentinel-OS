import os
from unittest.mock import MagicMock, patch

import pytest

from app.ai.base import ProviderConfigurationError, ProviderRequestError
from app.ai.providers import MockAIProvider, OpenAIProvider
from app.ai.service import (
    AIService,
    AIServiceConfigurationError,
    AIServiceProviderError,
    _build_provider,
)
from app.core.config import get_settings


class TestMockAIProvider:
    def test_mock_provider_construction(self):
        provider = MockAIProvider(model_name="test-model")
        assert provider.provider_name == "mock"
        assert provider.model_name == "test-model"
        assert provider.reasoning_effort is None

    def test_mock_provider_generates_response(self):
        provider = MockAIProvider(model_name="test-model")
        response = provider.generate_response("Hello")
        assert "Hello" in response
        assert "mock provider" in response.lower()

    def test_mock_provider_with_conversation_history(self):
        provider = MockAIProvider(model_name="test-model")
        history = [
            {"role": "user", "content": "First message"},
            {"role": "assistant", "content": "First response"},
        ]
        response = provider.generate_response("Second message", conversation_history=history)
        assert "Second message" in response
        assert "history entries: 2" in response


class TestOpenAIProvider:
    def test_openai_provider_requires_api_key(self):
        with pytest.raises(ProviderConfigurationError, match="API key is required"):
            OpenAIProvider(api_key="", model_name="gpt-4o-mini")

    def test_openai_provider_requires_model_name(self):
        with pytest.raises(ProviderConfigurationError, match="model name is required"):
            OpenAIProvider(api_key="test-key", model_name="")

    def test_openai_provider_construction(self):
        provider = OpenAIProvider(api_key="test-key", model_name="gpt-4o-mini")
        assert provider.provider_name == "openai"
        assert provider.model_name == "gpt-4o-mini"
        assert provider.reasoning_effort is None

    def test_openai_provider_with_gpt6_astra(self):
        provider = OpenAIProvider(api_key="test-key", model_name="gpt-6-astra")
        assert provider.provider_name == "openai"
        assert provider.model_name == "gpt-6-astra"

    def test_openai_provider_with_reasoning_effort(self):
        provider = OpenAIProvider(api_key="test-key", model_name="gpt-6-astra", reasoning_effort="medium")
        assert provider.provider_name == "openai"
        assert provider.model_name == "gpt-6-astra"
        assert provider.reasoning_effort == "medium"

    def test_openai_provider_with_invalid_reasoning_effort(self):
        with pytest.raises(ProviderConfigurationError, match="Invalid reasoning_effort"):
            OpenAIProvider(api_key="test-key", model_name="gpt-6-astra", reasoning_effort="invalid")

    def test_openai_provider_reasoning_effort_case_insensitive(self):
        provider = OpenAIProvider(api_key="test-key", model_name="gpt-6-astra", reasoning_effort="HIGH")
        assert provider.reasoning_effort == "high"

    def test_openai_provider_all_valid_reasoning_efforts(self):
        valid_efforts = ["low", "medium", "high", "xhigh", "max"]
        for effort in valid_efforts:
            provider = OpenAIProvider(api_key="test-key", model_name="gpt-6-astra", reasoning_effort=effort)
            assert provider.reasoning_effort == effort

    @patch("app.ai.providers.openai.OpenAI")
    def test_openai_provider_generates_response(self, mock_openai_class):
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "Test response"
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai_class.return_value = mock_client

        provider = OpenAIProvider(api_key="test-key", model_name="gpt-4o-mini")
        response = provider.generate_response("Hello")

        assert response == "Test response"
        mock_client.chat.completions.create.assert_called_once()
        call_args = mock_client.chat.completions.create.call_args
        assert call_args.kwargs["model"] == "gpt-4o-mini"
        assert call_args.kwargs["messages"][-1] == {"role": "user", "content": "Hello"}
        assert "reasoning_effort" not in call_args.kwargs

    @patch("app.ai.providers.openai.OpenAI")
    def test_openai_provider_generates_response_with_reasoning_effort(self, mock_openai_class):
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "Test response"
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai_class.return_value = mock_client

        provider = OpenAIProvider(api_key="test-key", model_name="gpt-6-astra", reasoning_effort="medium")
        response = provider.generate_response("Hello")

        assert response == "Test response"
        mock_client.chat.completions.create.assert_called_once()
        call_args = mock_client.chat.completions.create.call_args
        assert call_args.kwargs["model"] == "gpt-6-astra"
        assert call_args.kwargs["reasoning_effort"] == "medium"
        assert call_args.kwargs["messages"][-1] == {"role": "user", "content": "Hello"}
        assert "reasoning_effort" not in call_args.kwargs

    @patch("app.ai.providers.openai.OpenAI")
    def test_openai_provider_generates_response_with_reasoning_effort(self, mock_openai_class):
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "Test response"
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai_class.return_value = mock_client

        provider = OpenAIProvider(api_key="test-key", model_name="gpt-6-astra", reasoning_effort="medium")
        response = provider.generate_response("Hello")

        assert response == "Test response"
        mock_client.chat.completions.create.assert_called_once()
        call_args = mock_client.chat.completions.create.call_args
        assert call_args.kwargs["model"] == "gpt-6-astra"
        assert call_args.kwargs["reasoning_effort"] == "medium"
        assert call_args.kwargs["messages"][-1] == {"role": "user", "content": "Hello"}

    @patch("app.ai.providers.openai.OpenAI")
    def test_openai_provider_with_conversation_history(self, mock_openai_class):
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "Test response"
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai_class.return_value = mock_client

        provider = OpenAIProvider(api_key="test-key", model_name="gpt-4o-mini")
        history = [
            {"role": "user", "content": "First message"},
            {"role": "assistant", "content": "First response"},
        ]
        response = provider.generate_response("Second message", conversation_history=history)

        assert response == "Test response"
        call_args = mock_client.chat.completions.create.call_args
        messages = call_args.kwargs["messages"]
        assert len(messages) == 3
        assert messages[0] == {"role": "user", "content": "First message"}
        assert messages[1] == {"role": "assistant", "content": "First response"}
        assert messages[2] == {"role": "user", "content": "Second message"}

    @patch("app.ai.providers.openai.OpenAI")
    def test_openai_provider_handles_empty_response(self, mock_openai_class):
        from openai import OpenAIError

        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.choices = []
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai_class.return_value = mock_client

        provider = OpenAIProvider(api_key="test-key", model_name="gpt-4o-mini")
        with pytest.raises(ProviderRequestError, match="empty response"):
            provider.generate_response("Hello")

    @patch("app.ai.providers.openai.OpenAI")
    def test_openai_provider_handles_api_error(self, mock_openai_class):
        from openai import OpenAIError

        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = OpenAIError("API error")
        mock_openai_class.return_value = mock_client

        provider = OpenAIProvider(api_key="test-key", model_name="gpt-4o-mini")
        with pytest.raises(ProviderRequestError, match="API request failed"):
            provider.generate_response("Hello")

    @patch("app.ai.providers.openai.OpenAI")
    def test_openai_provider_handles_unexpected_error(self, mock_openai_class):
        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = RuntimeError("Unexpected error")
        mock_openai_class.return_value = mock_client

        provider = OpenAIProvider(api_key="test-key", model_name="gpt-4o-mini")
        with pytest.raises(ProviderRequestError, match="provider request failed"):
            provider.generate_response("Hello")


class TestProviderSelection:
    def test_provider_selection_chooses_mock(self):
        settings = MagicMock()
        settings.AI_PROVIDER = "mock"
        settings.AI_MODEL = "test-model"
        settings.AI_API_KEY = None

        provider = _build_provider(settings)
        assert isinstance(provider, MockAIProvider)
        assert provider.model_name == "test-model"

    def test_provider_selection_chooses_openai_with_key(self):
        settings = MagicMock()
        settings.AI_PROVIDER = "openai"
        settings.AI_MODEL = "gpt-4o-mini"
        settings.AI_API_KEY = "test-key"
        settings.AI_REASONING_EFFORT = None

        provider = _build_provider(settings)
        assert isinstance(provider, OpenAIProvider)
        assert provider.model_name == "gpt-4o-mini"
        assert provider.reasoning_effort is None

    def test_provider_selection_chooses_openai_with_reasoning_effort(self):
        settings = MagicMock()
        settings.AI_PROVIDER = "openai"
        settings.AI_MODEL = "gpt-6-astra"
        settings.AI_API_KEY = "test-key"
        settings.AI_REASONING_EFFORT = "high"

        provider = _build_provider(settings)
        assert isinstance(provider, OpenAIProvider)
        assert provider.model_name == "gpt-6-astra"
        assert provider.reasoning_effort == "high"

    def test_provider_selection_fails_without_openai_key(self):
        settings = MagicMock()
        settings.AI_PROVIDER = "openai"
        settings.AI_MODEL = "gpt-4o-mini"
        settings.AI_API_KEY = None
        settings.AI_REASONING_EFFORT = None

        with pytest.raises(ProviderConfigurationError, match="AI_API_KEY"):
            _build_provider(settings)

    def test_provider_selection_fails_with_unsupported_provider(self):
        settings = MagicMock()
        settings.AI_PROVIDER = "unsupported"
        settings.AI_MODEL = "test-model"
        settings.AI_API_KEY = None
        settings.AI_REASONING_EFFORT = None

        with pytest.raises(ProviderConfigurationError, match="Unsupported AI provider"):
            _build_provider(settings)

    def test_provider_selection_fails_with_invalid_reasoning_effort(self):
        settings = MagicMock()
        settings.AI_PROVIDER = "openai"
        settings.AI_MODEL = "gpt-6-astra"
        settings.AI_API_KEY = "test-key"
        settings.AI_REASONING_EFFORT = "invalid"

        with pytest.raises(ProviderConfigurationError, match="Invalid reasoning_effort"):
            _build_provider(settings)

    def test_provider_selection_case_insensitive(self):
        settings = MagicMock()
        settings.AI_PROVIDER = "Mock"
        settings.AI_MODEL = "test-model"
        settings.AI_API_KEY = None
        settings.AI_REASONING_EFFORT = None

        provider = _build_provider(settings)
        assert isinstance(provider, MockAIProvider)


class TestAIService:
    def test_ai_service_construction_with_mock(self):
        provider = MockAIProvider(model_name="test-model")
        service = AIService(provider)
        assert service.provider == provider

    @patch("app.ai.service._build_provider")
    def test_ai_service_from_settings_with_mock(self, mock_build):
        mock_build.return_value = MockAIProvider(model_name="test-model")
        settings = MagicMock()
        settings.AI_PROVIDER = "mock"
        settings.AI_MODEL = "test-model"
        settings.AI_REASONING_EFFORT = None

        service = AIService.from_settings(settings)
        assert isinstance(service.provider, MockAIProvider)

    @patch("app.ai.service._build_provider")
    def test_ai_service_from_settings_with_openai(self, mock_build):
        mock_build.return_value = OpenAIProvider(
            api_key="test-key", model_name="gpt-4o-mini"
        )
        settings = MagicMock()
        settings.AI_PROVIDER = "openai"
        settings.AI_MODEL = "gpt-4o-mini"
        settings.AI_API_KEY = "test-key"
        settings.AI_REASONING_EFFORT = None

        service = AIService.from_settings(settings)
        assert isinstance(service.provider, OpenAIProvider)

    @patch("app.ai.service._build_provider")
    def test_ai_service_from_settings_handles_config_error(self, mock_build):
        mock_build.side_effect = ProviderConfigurationError("bad config")
        settings = MagicMock()
        settings.AI_REASONING_EFFORT = None

        with pytest.raises(AIServiceConfigurationError, match="configuration is invalid"):
            AIService.from_settings(settings)

    def test_ai_service_generate_response_success(self):
        provider = MockAIProvider(model_name="test-model")
        service = AIService(provider)
        response = service.generate_response("Hello")
        assert response.provider == "mock"
        assert response.model == "test-model"
        assert "Hello" in response.response

    def test_ai_service_handles_provider_request_error(self):
        provider = MagicMock()
        provider.provider_name = "test"
        provider.model_name = "test-model"
        provider.reasoning_effort = None
        provider.generate_response.side_effect = ProviderRequestError("boom")
        service = AIService(provider)

        with pytest.raises(AIServiceProviderError, match="request failed"):
            service.generate_response("Hello")

    def test_ai_service_handles_unexpected_provider_error(self):
        provider = MagicMock()
        provider.provider_name = "test"
        provider.model_name = "test-model"
        provider.reasoning_effort = None
        provider.generate_response.side_effect = RuntimeError("boom")
        service = AIService(provider)

        with pytest.raises(AIServiceProviderError, match="request failed"):
            service.generate_response("Hello")


class TestEnvironmentConfiguration:
    def test_default_provider_is_mock(self):
        original_provider = os.environ.get("AI_PROVIDER")
        try:
            os.environ["AI_PROVIDER"] = "mock"
            get_settings.cache_clear()
            settings = get_settings()
            assert settings.AI_PROVIDER == "mock"
        finally:
            if original_provider is not None:
                os.environ["AI_PROVIDER"] = original_provider
            else:
                os.environ.pop("AI_PROVIDER", None)
            get_settings.cache_clear()

    def test_openai_provider_requires_api_key_in_env(self):
        original_provider = os.environ.get("AI_PROVIDER")
        original_key = os.environ.get("AI_API_KEY")
        original_reasoning = os.environ.get("AI_REASONING_EFFORT")
        try:
            os.environ["AI_PROVIDER"] = "openai"
            os.environ["AI_API_KEY"] = ""
            get_settings.cache_clear()
            settings = get_settings()
            
            with pytest.raises(ProviderConfigurationError, match="AI_API_KEY"):
                _build_provider(settings)
        finally:
            if original_provider is not None:
                os.environ["AI_PROVIDER"] = original_provider
            else:
                os.environ.pop("AI_PROVIDER", None)
            if original_key is not None:
                os.environ["AI_API_KEY"] = original_key
            else:
                os.environ.pop("AI_API_KEY", None)
            if original_reasoning is not None:
                os.environ["AI_REASONING_EFFORT"] = original_reasoning
            else:
                os.environ.pop("AI_REASONING_EFFORT", None)
            get_settings.cache_clear()

    def test_gpt6_astra_configuration_in_env(self):
        original_provider = os.environ.get("AI_PROVIDER")
        original_model = os.environ.get("AI_MODEL")
        original_key = os.environ.get("AI_API_KEY")
        original_reasoning = os.environ.get("AI_REASONING_EFFORT")
        try:
            os.environ["AI_PROVIDER"] = "openai"
            os.environ["AI_MODEL"] = "gpt-6-astra"
            os.environ["AI_API_KEY"] = "test-key"
            os.environ["AI_REASONING_EFFORT"] = "medium"
            get_settings.cache_clear()
            settings = get_settings()
            
            provider = _build_provider(settings)
            assert provider.model_name == "gpt-6-astra"
            assert provider.reasoning_effort == "medium"
        finally:
            if original_provider is not None:
                os.environ["AI_PROVIDER"] = original_provider
            else:
                os.environ.pop("AI_PROVIDER", None)
            if original_model is not None:
                os.environ["AI_MODEL"] = original_model
            else:
                os.environ.pop("AI_MODEL", None)
            if original_key is not None:
                os.environ["AI_API_KEY"] = original_key
            else:
                os.environ.pop("AI_API_KEY", None)
            if original_reasoning is not None:
                os.environ["AI_REASONING_EFFORT"] = original_reasoning
            else:
                os.environ.pop("AI_REASONING_EFFORT", None)
            get_settings.cache_clear()

    def test_mock_provider_works_without_reasoning_effort(self):
        original_provider = os.environ.get("AI_PROVIDER")
        original_model = os.environ.get("AI_MODEL")
        original_reasoning = os.environ.get("AI_REASONING_EFFORT")
        try:
            os.environ["AI_PROVIDER"] = "mock"
            os.environ["AI_MODEL"] = "test-model"
            get_settings.cache_clear()
            settings = get_settings()
            
            provider = _build_provider(settings)
            assert isinstance(provider, MockAIProvider)
            assert provider.reasoning_effort is None
        finally:
            if original_provider is not None:
                os.environ["AI_PROVIDER"] = original_provider
            else:
                os.environ.pop("AI_PROVIDER", None)
            if original_model is not None:
                os.environ["AI_MODEL"] = original_model
            else:
                os.environ.pop("AI_MODEL", None)
            if original_reasoning is not None:
                os.environ["AI_REASONING_EFFORT"] = original_reasoning
            else:
                os.environ.pop("AI_REASONING_EFFORT", None)
            get_settings.cache_clear()

    def test_no_secret_leakage_in_provider_response(self):
        provider = OpenAIProvider(api_key="secret-key-12345", model_name="gpt-6-astra")
        assert "secret-key-12345" not in str(provider)
        assert "secret-key-12345" not in provider.model_name
        assert "secret-key-12345" not in provider.provider_name

    def test_no_secret_leakage_in_error_messages(self):
        try:
            OpenAIProvider(api_key="", model_name="gpt-6-astra")
            assert False, "Should have raised ProviderConfigurationError"
        except ProviderConfigurationError as e:
            assert "secret" not in str(e).lower()
            assert "key" not in str(e).lower() or "required" in str(e).lower()

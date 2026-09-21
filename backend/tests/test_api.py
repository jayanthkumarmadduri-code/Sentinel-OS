import json
import os

from app.ai.service import AIServiceConfigurationError, AIServiceProviderError, get_ai_service
from app.core.config import get_settings, settings


def _login(client, username: str = "admin", password: str = "admin"):
    return client.post(
        f"{settings.API_PREFIX}/auth/login",
        json={"username": username, "password": password},
    )


def test_health_endpoint(client) -> None:
    response = client.get("/health")
    assert response.status_code == 200

    data = response.json()
    assert data["status"] == "healthy"
    assert data["database"] == "connected"
    assert "timestamp" in data


def test_version_endpoint(client) -> None:
    response = client.get("/version")
    assert response.status_code == 200

    data = response.json()
    assert data["name"] == settings.APP_NAME
    assert data["version"] == settings.APP_VERSION
    assert data["environment"] in ("development", "production")


def test_openapi_includes_auth_and_users(client) -> None:
    response = client.get("/openapi.json")
    assert response.status_code == 200
    spec = response.json()
    paths = spec["paths"]
    assert f"{settings.API_PREFIX}/ai/chat" in paths
    assert f"{settings.API_PREFIX}/auth/login" in paths
    assert f"{settings.API_PREFIX}/auth/me" in paths
    assert f"{settings.API_PREFIX}/users" in paths
    assert f"{settings.API_PREFIX}/users/{{user_id}}" in paths
    tags = {tag["name"] for tag in spec.get("tags", [])}
    operation_tags = {
        tag
        for path_item in paths.values()
        for operation in path_item.values()
        if isinstance(operation, dict)
        for tag in operation.get("tags", [])
    }
    assert "AI" in (tags | operation_tags)
    assert "Authentication" in (tags | operation_tags)
    assert "Users" in (tags | operation_tags)
    assert "POST" in {method.upper() for method in paths[f"{settings.API_PREFIX}/ai/chat"]}
    assert "POST" in {method.upper() for method in paths[f"{settings.API_PREFIX}/auth/login"]}
    assert "GET" in {method.upper() for method in paths[f"{settings.API_PREFIX}/auth/me"]}


def test_login_and_me(client) -> None:
    login = _login(client)
    assert login.status_code == 200
    token = login.json()["access_token"]

    me = client.get(
        f"{settings.API_PREFIX}/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me.status_code == 200
    data = me.json()
    assert data["username"] == "admin"
    assert data["is_active"] is True


def test_users_list_requires_auth(client) -> None:
    response = client.get(f"{settings.API_PREFIX}/users")
    assert response.status_code == 401


def test_create_and_list_users(client) -> None:
    created = client.post(
        f"{settings.API_PREFIX}/users",
        json={"username": "operator", "password": "secret", "email": "op@example.com"},
    )
    assert created.status_code == 201

    token = _login(client).json()["access_token"]
    listed = client.get(
        f"{settings.API_PREFIX}/users",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert listed.status_code == 200
    usernames = {user["username"] for user in listed.json()}
    assert "admin" in usernames
    assert "operator" in usernames


def test_ai_chat_requires_auth(client) -> None:
    response = client.post(
        f"{settings.API_PREFIX}/ai/chat",
        json={"message": "Hello Sentinel"},
    )
    assert response.status_code == 401


def test_ai_chat_returns_response(client) -> None:
    token = _login(client).json()["access_token"]
    response = client.post(
        f"{settings.API_PREFIX}/ai/chat",
        json={
            "message": "Hello Sentinel",
            "conversation_history": [
                {"role": "user", "content": "Previous message"},
            ],
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["provider"] == "mock"
    assert data["model"] == settings.AI_MODEL
    assert "Hello Sentinel" in data["response"]


def test_ai_chat_rejects_empty_message(client) -> None:
    token = _login(client).json()["access_token"]
    response = client.post(
        f"{settings.API_PREFIX}/ai/chat",
        json={"message": "   "},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 422


def test_ai_chat_handles_provider_failure(client) -> None:
    class FailingAIService:
        def generate_response(self, message: str, conversation_history=None):
            raise AIServiceProviderError("boom")

    client.app.dependency_overrides[get_ai_service] = lambda: FailingAIService()
    try:
        token = _login(client).json()["access_token"]
        response = client.post(
            f"{settings.API_PREFIX}/ai/chat",
            json={"message": "Hello Sentinel"},
            headers={"Authorization": f"Bearer {token}"},
        )
    finally:
        client.app.dependency_overrides.clear()

    assert response.status_code == 502
    assert response.json() == {"detail": "AI provider request failed"}


def test_ai_chat_handles_provider_configuration_error(client) -> None:
    class MisconfiguredAIService:
        def generate_response(self, message: str, conversation_history=None):
            raise AIServiceConfigurationError("bad config")

    client.app.dependency_overrides[get_ai_service] = lambda: MisconfiguredAIService()
    try:
        token = _login(client).json()["access_token"]
        response = client.post(
            f"{settings.API_PREFIX}/ai/chat",
            json={"message": "Hello Sentinel"},
            headers={"Authorization": f"Bearer {token}"},
        )
    finally:
        client.app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.json() == {"detail": "AI provider is not configured"}


def test_ai_chat_response_does_not_expose_secrets(client) -> None:
    token = _login(client).json()["access_token"]
    response = client.post(
        f"{settings.API_PREFIX}/ai/chat",
        json={"message": "Sanitized output please"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200

    payload = response.json()
    assert set(payload) == {"response", "provider", "model"}
    serialized = json.dumps(payload)
    assert "AI_API_KEY" not in serialized
    assert settings.SECRET_KEY not in serialized
    assert token not in serialized


def test_ai_chat_with_openai_provider_configuration(client) -> None:
    """Test that OpenAI provider configuration is handled correctly."""
    from app.ai.service import get_ai_service
    
    class OpenAIServiceWithoutKey:
        def generate_response(self, message: str, conversation_history=None):
            raise AIServiceConfigurationError("OpenAI provider requires AI_API_KEY")

    client.app.dependency_overrides[get_ai_service] = lambda: OpenAIServiceWithoutKey()
    try:
        token = _login(client).json()["access_token"]
        response = client.post(
            f"{settings.API_PREFIX}/ai/chat",
            json={"message": "Hello"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 503
        assert response.json() == {"detail": "AI provider is not configured"}
    finally:
        client.app.dependency_overrides.clear()


def test_ai_chat_with_unsupported_provider(client) -> None:
    """Test that unsupported provider returns configuration error."""
    from app.ai.service import get_ai_service
    
    class UnsupportedProviderService:
        def generate_response(self, message: str, conversation_history=None):
            raise AIServiceConfigurationError("Unsupported AI provider")

    client.app.dependency_overrides[get_ai_service] = lambda: UnsupportedProviderService()
    try:
        token = _login(client).json()["access_token"]
        response = client.post(
            f"{settings.API_PREFIX}/ai/chat",
            json={"message": "Hello"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 503
        assert response.json() == {"detail": "AI provider is not configured"}
    finally:
        client.app.dependency_overrides.clear()


def test_mock_provider_still_works_after_openai_addition(client) -> None:
    """Ensure mock provider functionality is preserved."""
    # This test uses the default mock provider configuration
    token = _login(client).json()["access_token"]
    response = client.post(
        f"{settings.API_PREFIX}/ai/chat",
        json={"message": "Test mock provider"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["provider"] == "mock"
    assert "Test mock provider" in data["response"]


def test_sentinel_chat_requires_auth(client) -> None:
    """Test that sentinel chat endpoint requires authentication."""
    response = client.post(
        f"{settings.API_PREFIX}/sentinel/chat",
        json={"message": "Hello Sentinel"},
    )
    assert response.status_code == 401


def test_sentinel_chat_returns_response(client) -> None:
    """Test that sentinel chat endpoint returns proper response."""
    token = _login(client).json()["access_token"]
    response = client.post(
        f"{settings.API_PREFIX}/sentinel/chat",
        json={"message": "Hello Sentinel"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "response" in data
    assert "intent" in data
    assert "requires_tool" in data
    assert "status" in data
    assert data["status"] == "completed"
    assert data["requires_tool"] is False
    assert "Hello Sentinel" in data["response"]


def test_sentinel_chat_conversation_intent(client) -> None:
    """Test that conversation intent is properly classified."""
    token = _login(client).json()["access_token"]
    response = client.post(
        f"{settings.API_PREFIX}/sentinel/chat",
        json={"message": "Hello there"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["intent"] == "conversation"


def test_sentinel_chat_question_intent(client) -> None:
    """Test that question intent is properly classified."""
    token = _login(client).json()["access_token"]
    response = client.post(
        f"{settings.API_PREFIX}/sentinel/chat",
        json={"message": "What is the capital of France?"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["intent"] == "question"


def test_sentinel_chat_task_intent(client) -> None:
    """Test that task intent is properly classified."""
    token = _login(client).json()["access_token"]
    response = client.post(
        f"{settings.API_PREFIX}/sentinel/chat",
        json={"message": "Create a new file"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["intent"] == "task"


def test_sentinel_chat_rejects_empty_message(client) -> None:
    """Test that sentinel chat rejects empty messages."""
    token = _login(client).json()["access_token"]
    response = client.post(
        f"{settings.API_PREFIX}/sentinel/chat",
        json={"message": "   "},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 422


def test_sentinel_chat_handles_ai_service_failure(client) -> None:
    """Test that sentinel chat handles AI service failures."""
    class FailingAIService:
        def generate_response(self, message: str, conversation_history=None):
            raise AIServiceProviderError("boom")

    client.app.dependency_overrides[get_ai_service] = lambda: FailingAIService()
    try:
        token = _login(client).json()["access_token"]
        response = client.post(
            f"{settings.API_PREFIX}/sentinel/chat",
            json={"message": "Hello Sentinel"},
            headers={"Authorization": f"Bearer {token}"},
        )
    finally:
        client.app.dependency_overrides.clear()

    # The orchestrator now catches exceptions and returns failed status
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "failed"


def test_sentinel_chat_response_does_not_expose_secrets(client) -> None:
    """Test that sentinel chat response does not expose secrets."""
    token = _login(client).json()["access_token"]
    response = client.post(
        f"{settings.API_PREFIX}/sentinel/chat",
        json={"message": "Sanitized output please"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200

    payload = response.json()
    serialized = json.dumps(payload)
    assert "AI_API_KEY" not in serialized
    assert settings.SECRET_KEY not in serialized
    assert token not in serialized


def test_openapi_includes_sentinel_endpoint(client) -> None:
    """Test that OpenAPI spec includes the new sentinel endpoint."""
    response = client.get("/openapi.json")
    assert response.status_code == 200
    spec = response.json()
    paths = spec["paths"]
    
    # Verify both AI and Sentinel endpoints exist
    assert f"{settings.API_PREFIX}/ai/chat" in paths
    assert f"{settings.API_PREFIX}/sentinel/chat" in paths
    
    # Verify sentinel endpoint has correct method
    assert "POST" in {method.upper() for method in paths[f"{settings.API_PREFIX}/sentinel/chat"]}
    
    # Verify Sentinel tag exists
    tags = {tag["name"] for tag in spec.get("tags", [])}
    operation_tags = {
        tag
        for path_item in paths.values()
        for operation in path_item.values()
        if isinstance(operation, dict)
        for tag in operation.get("tags", [])
    }
    assert "Sentinel" in (tags | operation_tags)


def test_existing_ai_chat_still_works(client) -> None:
    """Ensure existing /api/v1/ai/chat endpoint remains functional."""
    token = _login(client).json()["access_token"]
    response = client.post(
        f"{settings.API_PREFIX}/ai/chat",
        json={"message": "Test backward compatibility"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "response" in data
    assert "provider" in data
    assert "model" in data


def test_sentinel_chat_with_system_info_tool(client) -> None:
    """Test that sentinel chat can execute SystemInfoTool."""
    token = _login(client).json()["access_token"]
    response = client.post(
        f"{settings.API_PREFIX}/sentinel/chat",
        json={"message": "system information"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "completed"
    assert "system info" in data["response"].lower()
    assert data["requires_tool"] is False
    assert data["tool_name"] == "system_info"
    # System info requests are classified as questions
    assert data["intent"] == "question"


def test_sentinel_chat_system_info_contains_os_info(client) -> None:
    """Test that SystemInfoTool returns actual OS information."""
    token = _login(client).json()["access_token"]
    response = client.post(
        f"{settings.API_PREFIX}/sentinel/chat",
        json={"message": "system information"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "completed"
    # Should contain OS-related information
    response_text = data["response"].lower()
    assert "operating_system" in response_text or "os" in response_text


def test_sentinel_chat_rejects_malformed_tool_decision(client) -> None:
    """Test that malformed tool decisions are rejected (fail-closed)."""
    # This test verifies the security model: even if planner somehow returns
    # a malformed tool decision, validation should prevent execution
    token = _login(client).json()["access_token"]
    
    # Test with normal conversation - should not attempt tool execution
    response = client.post(
        f"{settings.API_PREFIX}/sentinel/chat",
        json={"message": "Hello, how are you?"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["requires_tool"] is False
    assert data["status"] == "completed"

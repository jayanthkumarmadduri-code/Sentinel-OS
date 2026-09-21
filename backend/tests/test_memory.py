"""Comprehensive tests for Phase 5 Memory implementation."""

import pytest
from fastapi import status


class TestMemoryAbstraction:
    """Test memory abstraction layer."""

    def test_memory_type_validation(self):
        """Test memory type enum validation."""
        from app.memory.models import MemoryType

        # Valid types
        assert MemoryType.is_valid("preference")
        assert MemoryType.is_valid("fact")
        assert MemoryType.is_valid("context")

        # Invalid types
        assert not MemoryType.is_valid("invalid")
        assert not MemoryType.is_valid("secret")
        assert not MemoryType.is_valid("")


class TestMemorySecurity:
    """Test memory security validation."""

    def test_reject_password(self):
        """Test that password is rejected."""
        from app.memory.security import MemorySecurityError, MemorySecurityValidator

        validator = MemorySecurityValidator()
        with pytest.raises(MemorySecurityError, match="sensitive information"):
            validator.validate_content("my password is secret123")

    def test_reject_api_key(self):
        """Test that API key is rejected."""
        from app.memory.security import MemorySecurityError, MemorySecurityValidator

        validator = MemorySecurityValidator()
        with pytest.raises(MemorySecurityError, match="sensitive information"):
            validator.validate_content("api_key: sk-1234567890")

    def test_reject_secret(self):
        """Test that secret is rejected."""
        from app.memory.security import MemorySecurityError, MemorySecurityValidator

        validator = MemorySecurityValidator()
        with pytest.raises(MemorySecurityError, match="sensitive information"):
            validator.validate_content("my secret code is 123")

    def test_reject_access_token(self):
        """Test that access token is rejected."""
        from app.memory.security import MemorySecurityError, MemorySecurityValidator

        validator = MemorySecurityValidator()
        with pytest.raises(MemorySecurityError, match="sensitive information"):
            validator.validate_content("access_token: abc123")

    def test_reject_token(self):
        """Test that token is rejected."""
        from app.memory.security import MemorySecurityError, MemorySecurityValidator

        validator = MemorySecurityValidator()
        with pytest.raises(MemorySecurityError, match="sensitive information"):
            validator.validate_content("token: xyz789")

    def test_reject_credential(self):
        """Test that credential is rejected."""
        from app.memory.security import MemorySecurityError, MemorySecurityValidator

        validator = MemorySecurityValidator()
        with pytest.raises(MemorySecurityError, match="sensitive information"):
            validator.validate_content("my credential is admin")

    def test_reject_authorization_header(self):
        """Test that authorization header is rejected."""
        from app.memory.security import MemorySecurityError, MemorySecurityValidator

        validator = MemorySecurityValidator()
        with pytest.raises(MemorySecurityError, match="sensitive information"):
            validator.validate_content("authorization header: Bearer token")

    def test_reject_bearer_token(self):
        """Test that bearer token is rejected."""
        from app.memory.security import MemorySecurityError, MemorySecurityValidator

        validator = MemorySecurityValidator()
        with pytest.raises(MemorySecurityError, match="sensitive information"):
            validator.validate_content("bearer token: abc123")

    def test_reject_private_key(self):
        """Test that private key is rejected."""
        from app.memory.security import MemorySecurityError, MemorySecurityValidator

        validator = MemorySecurityValidator()
        with pytest.raises(MemorySecurityError, match="sensitive information"):
            validator.validate_content("private key: -----BEGIN")

    def test_reject_empty_content(self):
        """Test that empty content is rejected."""
        from app.memory.security import MemorySecurityError, MemorySecurityValidator

        validator = MemorySecurityValidator()
        with pytest.raises(MemorySecurityError, match="cannot be empty"):
            validator.validate_content("")

    def test_reject_whitespace_only(self):
        """Test that whitespace-only content is rejected."""
        from app.memory.security import MemorySecurityError, MemorySecurityValidator

        validator = MemorySecurityValidator()
        with pytest.raises(MemorySecurityError, match="cannot be empty"):
            validator.validate_content("   ")

    def test_reject_excessive_content_length(self):
        """Test that excessive content length is rejected."""
        from app.memory.security import MemorySecurityError, MemorySecurityValidator

        validator = MemorySecurityValidator(max_content_length=100)
        with pytest.raises(MemorySecurityError, match="exceeds maximum length"):
            validator.validate_content("a" * 101)

    def test_reject_memory_count_limit(self):
        """Test that memory count limit is enforced."""
        from app.memory.security import MemorySecurityError, MemorySecurityValidator

        validator = MemorySecurityValidator(max_memories_per_user=10)
        with pytest.raises(MemorySecurityError, match="maximum memory limit"):
            validator.validate_memory_count(10)

    def test_clamp_recall_limit(self):
        """Test that recall limit is clamped to maximum."""
        from app.memory.security import MemorySecurityValidator

        validator = MemorySecurityValidator(max_recall_limit=10)
        assert validator.validate_recall_limit(5) == 5
        assert validator.validate_recall_limit(15) == 10
        assert validator.validate_recall_limit(100) == 10

    def test_accept_safe_content(self):
        """Test that safe content is accepted."""
        from app.memory.security import MemorySecurityValidator

        validator = MemorySecurityValidator()
        assert validator.validate_content("I prefer dark mode") is True
        assert validator.validate_content("My favorite language is Python") is True
        assert validator.validate_content("I work at a tech company") is True


class TestShortTermMemory:
    """Test short-term memory implementation."""

    def test_empty_history(self):
        """Test that empty history returns empty list."""
        from app.memory.short_term import InMemoryShortTermMemory

        stm = InMemoryShortTermMemory(max_history=20)
        assert stm.get_history(user_id=1, limit=10) == []

    def test_add_message(self):
        """Test adding messages to history."""
        from app.memory.short_term import InMemoryShortTermMemory

        stm = InMemoryShortTermMemory(max_history=20)
        stm.add_message(user_id=1, role="user", content="Hello")
        history = stm.get_history(user_id=1, limit=10)
        assert len(history) == 1
        assert history[0]["role"] == "user"
        assert history[0]["content"] == "Hello"

    def test_bounded_history(self):
        """Test that history is bounded by max_history."""
        from app.memory.short_term import InMemoryShortTermMemory

        stm = InMemoryShortTermMemory(max_history=5)
        for i in range(10):
            stm.add_message(user_id=1, role="user", content=f"Message {i}")

        history = stm.get_history(user_id=1, limit=10)
        assert len(history) == 5
        # Should keep the newest 5 messages
        assert history[0]["content"] == "Message 5"
        assert history[-1]["content"] == "Message 9"

    def test_user_isolation(self):
        """Test that users have separate histories."""
        from app.memory.short_term import InMemoryShortTermMemory

        stm = InMemoryShortTermMemory(max_history=20)
        stm.add_message(user_id=1, role="user", content="User 1 message")
        stm.add_message(user_id=2, role="user", content="User 2 message")

        history_1 = stm.get_history(user_id=1, limit=10)
        history_2 = stm.get_history(user_id=2, limit=10)

        assert len(history_1) == 1
        assert len(history_2) == 1
        assert history_1[0]["content"] == "User 1 message"
        assert history_2[0]["content"] == "User 2 message"

    def test_clear_history(self):
        """Test clearing history."""
        from app.memory.short_term import InMemoryShortTermMemory

        stm = InMemoryShortTermMemory(max_history=20)
        stm.add_message(user_id=1, role="user", content="Hello")
        stm.clear_history(user_id=1)
        assert stm.get_history(user_id=1, limit=10) == []

    def test_get_current_size(self):
        """Test getting current history size."""
        from app.memory.short_term import InMemoryShortTermMemory

        stm = InMemoryShortTermMemory(max_history=20)
        assert stm.get_current_size(user_id=1) == 0
        stm.add_message(user_id=1, role="user", content="Hello")
        assert stm.get_current_size(user_id=1) == 1


class TestMemoryAPI:
    """Test memory API endpoints."""

    def test_unauthenticated_memory_request_rejected(self, client):
        """Test that unauthenticated requests are rejected."""
        response = client.post("/api/v1/memory", json={"memory_type": "preference", "content": "test"})
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_valid_create_memory(self, client):
        """Test creating a valid memory."""
        # Login first
        login_response = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "admin"},
        )
        token = login_response.json()["access_token"]

        # Create memory
        response = client.post(
            "/api/v1/memory",
            headers={"Authorization": f"Bearer {token}"},
            json={"memory_type": "preference", "content": "I prefer dark mode"},
        )
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["memory_type"] == "preference"
        assert data["content"] == "I prefer dark mode"
        assert data["is_active"] is True

    def test_invalid_memory_type_rejected(self, client):
        """Test that invalid memory type is rejected."""
        # Login first
        login_response = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "admin"},
        )
        token = login_response.json()["access_token"]

        # Try invalid type
        response = client.post(
            "/api/v1/memory",
            headers={"Authorization": f"Bearer {token}"},
            json={"memory_type": "invalid", "content": "test"},
        )
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_sensitive_content_rejected(self, client):
        """Test that sensitive content is rejected."""
        # Login first
        login_response = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "admin"},
        )
        token = login_response.json()["access_token"]

        # Try sensitive content
        response = client.post(
            "/api/v1/memory",
            headers={"Authorization": f"Bearer {token}"},
            json={"memory_type": "preference", "content": "my password is secret123"},
        )
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_valid_list_memories(self, client):
        """Test listing memories."""
        # Login first
        login_response = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "admin"},
        )
        token = login_response.json()["access_token"]

        # Create some memories
        response1 = client.post(
            "/api/v1/memory",
            headers={"Authorization": f"Bearer {token}"},
            json={"memory_type": "preference", "content": "I prefer dark mode"},
        )
        assert response1.status_code == status.HTTP_201_CREATED

        response2 = client.post(
            "/api/v1/memory",
            headers={"Authorization": f"Bearer {token}"},
            json={"memory_type": "fact", "content": "I work at tech company"},
        )
        assert response2.status_code == status.HTTP_201_CREATED

        # List memories
        response = client.get(
            "/api/v1/memory",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["count"] >= 2  # At least the 2 we created
        assert len(data["memories"]) >= 2

    def test_valid_get_memory(self, client):
        """Test getting a specific memory."""
        # Login first
        login_response = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "admin"},
        )
        token = login_response.json()["access_token"]

        # Create memory
        create_response = client.post(
            "/api/v1/memory",
            headers={"Authorization": f"Bearer {token}"},
            json={"memory_type": "preference", "content": "I prefer dark mode"},
        )
        memory_id = create_response.json()["id"]

        # Get memory
        response = client.get(
            f"/api/v1/memory/{memory_id}",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["id"] == memory_id
        assert data["content"] == "I prefer dark mode"

    def test_invalid_memory_id(self, client):
        """Test that invalid memory ID returns 404."""
        # Login first
        login_response = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "admin"},
        )
        token = login_response.json()["access_token"]

        # Try to get non-existent memory
        response = client.get(
            "/api/v1/memory/99999",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_valid_update_memory(self, client):
        """Test updating a memory."""
        # Login first
        login_response = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "admin"},
        )
        token = login_response.json()["access_token"]

        # Create memory
        create_response = client.post(
            "/api/v1/memory",
            headers={"Authorization": f"Bearer {token}"},
            json={"memory_type": "preference", "content": "I prefer dark mode"},
        )
        memory_id = create_response.json()["id"]

        # Update memory
        response = client.put(
            f"/api/v1/memory/{memory_id}",
            headers={"Authorization": f"Bearer {token}"},
            json={"content": "I prefer light mode"},
        )
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["content"] == "I prefer light mode"

    def test_valid_delete_memory(self, client):
        """Test deleting a memory."""
        # Login first
        login_response = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "admin"},
        )
        token = login_response.json()["access_token"]

        # Create memory
        create_response = client.post(
            "/api/v1/memory",
            headers={"Authorization": f"Bearer {token}"},
            json={"memory_type": "preference", "content": "I prefer dark mode"},
        )
        memory_id = create_response.json()["id"]

        # Delete memory
        response = client.delete(
            f"/api/v1/memory/{memory_id}",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == status.HTTP_204_NO_CONTENT

        # Verify it's deleted
        get_response = client.get(
            f"/api/v1/memory/{memory_id}",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert get_response.status_code == status.HTTP_404_NOT_FOUND


class TestUserIsolation:
    """Test user isolation for memory operations."""

    def test_cross_user_memory_access_fails(self, client):
        """Test that users cannot access each other's memories."""
        # Create two users via direct database manipulation for testing
        from app.database import SessionLocal
        from app.core.security import hash_password
        from app.models.user import User

        db = SessionLocal()
        try:
            # Clean up any existing test users
            db.query(User).filter(User.username.in_(["user1", "user2"])).delete()
            db.commit()

            user1 = User(username="user1", email=None, hashed_password=hash_password("pass1"), is_active=True)
            user2 = User(username="user2", email=None, hashed_password=hash_password("pass2"), is_active=True)
            db.add(user1)
            db.add(user2)
            db.commit()
            db.refresh(user1)
            db.refresh(user2)

            # Login as user1
            login1 = client.post("/api/v1/auth/login", json={"username": "user1", "password": "pass1"})
            token1 = login1.json()["access_token"]

            # Login as user2
            login2 = client.post("/api/v1/auth/login", json={"username": "user2", "password": "pass2"})
            token2 = login2.json()["access_token"]

            # User1 creates a memory
            create_response = client.post(
                "/api/v1/memory",
                headers={"Authorization": f"Bearer {token1}"},
                json={"memory_type": "preference", "content": "User1 prefers dark mode"},
            )
            memory_id = create_response.json()["id"]

            # User2 tries to access user1's memory
            response = client.get(
                f"/api/v1/memory/{memory_id}",
                headers={"Authorization": f"Bearer {token2}"},
            )
            assert response.status_code == status.HTTP_404_NOT_FOUND

            # User2 tries to update user1's memory
            response = client.put(
                f"/api/v1/memory/{memory_id}",
                headers={"Authorization": f"Bearer {token2}"},
                json={"content": "User2 change"},
            )
            # Should fail (either 404 or 422, as long as it's not successful)
            assert response.status_code in [status.HTTP_404_NOT_FOUND, status.HTTP_422_UNPROCESSABLE_ENTITY]

            # User2 tries to delete user1's memory
            response = client.delete(
                f"/api/v1/memory/{memory_id}",
                headers={"Authorization": f"Bearer {token2}"},
            )
            # Should fail (either 404 or 422, as long as it's not successful)
            assert response.status_code in [status.HTTP_404_NOT_FOUND, status.HTTP_422_UNPROCESSABLE_ENTITY]

            # User2 cannot list user1's memories
            response = client.get(
                "/api/v1/memory",
                headers={"Authorization": f"Bearer {token2}"},
            )
            assert response.status_code == status.HTTP_200_OK
            data = response.json()
            assert data["count"] == 0

        finally:
            # Clean up test users
            db.query(User).filter(User.username.in_(["user1", "user2"])).delete()
            db.commit()
            db.close()


class TestOrchestratorIntegration:
    """Test memory integration with SentinelOrchestrator."""

    def test_orchestrator_with_memory_disabled(self, client):
        """Test that orchestrator works when memory is disabled."""
        import os
        os.environ["MEMORY_ENABLED"] = "false"

        # Login
        login_response = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "admin"},
        )
        token = login_response.json()["access_token"]

        # Send chat request
        response = client.post(
            "/api/v1/sentinel/chat",
            headers={"Authorization": f"Bearer {token}"},
            json={"message": "Hello"},
        )
        assert response.status_code == status.HTTP_200_OK
        assert "response" in response.json()

        # Reset
        os.environ["MEMORY_ENABLED"] = "true"

    def test_orchestrator_conversation_still_works(self, client):
        """Test that normal conversation still works with memory."""
        # Login
        login_response = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "admin"},
        )
        token = login_response.json()["access_token"]

        # Send chat request
        response = client.post(
            "/api/v1/sentinel/chat",
            headers={"Authorization": f"Bearer {token}"},
            json={"message": "Hello"},
        )
        assert response.status_code == status.HTTP_200_OK
        assert "response" in response.json()

    def test_system_info_tool_still_works(self, client):
        """Test that SystemInfoTool still works with memory integration."""
        # Login
        login_response = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "admin"},
        )
        token = login_response.json()["access_token"]

        # Send system info request
        response = client.post(
            "/api/v1/sentinel/chat",
            headers={"Authorization": f"Bearer {token}"},
            json={"message": "What is the system information?"},
        )
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "response" in data
        # Should contain system info
        assert "System Info" in data["response"] or "operating_system" in data["response"].lower()


class TestRegression:
    """Regression tests to ensure existing functionality still works."""

    def test_health_endpoint(self, client):
        """Test that health endpoint still works."""
        response = client.get("/health")
        assert response.status_code == status.HTTP_200_OK

    def test_version_endpoint(self, client):
        """Test that version endpoint still works."""
        response = client.get("/version")
        assert response.status_code == status.HTTP_200_OK

    def test_authentication_still_works(self, client):
        """Test that authentication still works."""
        response = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "admin"},
        )
        assert response.status_code == status.HTTP_200_OK
        assert "access_token" in response.json()

    def test_ai_chat_still_works(self, client):
        """Test that AI chat endpoint still works."""
        # Login
        login_response = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "admin"},
        )
        token = login_response.json()["access_token"]

        # Send chat request
        response = client.post(
            "/api/v1/ai/chat",
            headers={"Authorization": f"Bearer {token}"},
            json={"message": "Hello"},
        )
        assert response.status_code == status.HTTP_200_OK
        assert "response" in response.json()

    def test_sentinel_chat_still_works(self, client):
        """Test that sentinel chat endpoint still works."""
        # Login
        login_response = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "admin"},
        )
        token = login_response.json()["access_token"]

        # Send chat request
        response = client.post(
            "/api/v1/sentinel/chat",
            headers={"Authorization": f"Bearer {token}"},
            json={"message": "Hello"},
        )
        assert response.status_code == status.HTTP_200_OK
        assert "response" in response.json()

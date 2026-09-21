# SentinelOS Backend

FastAPI backend for the SentinelOS AI desktop application.

## Tech Stack

- **FastAPI** — Web framework
- **SQLite** — Database (via SQLAlchemy)
- **Pydantic** — Data validation and settings
- **Uvicorn** — ASGI server

## Getting Started

```bash
cd backend

# Create virtual environment
python -m venv .venv

# Activate (Windows)
.venv\Scripts\activate

# Activate (macOS/Linux)
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env

# Run development server
python main.py
```

The API will be available at `http://127.0.0.1:8000`.

Interactive docs: `http://127.0.0.1:8000/docs`

## API Endpoints

| Method | Endpoint   | Description              |
|--------|------------|--------------------------|
| GET    | `/health`  | System health check      |
| GET    | `/version` | Application version info |
| POST   | `/api/v1/auth/login` | User authentication |
| GET    | `/api/v1/auth/me` | Current user info |
| POST   | `/api/v1/ai/chat` | AI chat endpoint |
| POST   | `/api/v1/sentinel/chat` | Sentinel orchestrator chat |
| POST   | `/api/v1/memory` | Create memory |
| GET    | `/api/v1/memory` | List memories |
| GET    | `/api/v1/memory/{id}` | Get specific memory |
| PUT    | `/api/v1/memory/{id}` | Update memory |
| DELETE | `/api/v1/memory/{id}` | Delete memory |

## Project Structure

```
backend/
├── app/
│   ├── api/            # Route definitions and API router
│   │   └── routes/     # Individual endpoint modules
│   ├── core/           # Configuration and logging
│   ├── services/       # Business logic layer
│   ├── models/         # SQLAlchemy ORM models
│   ├── schemas/        # Pydantic request/response schemas
│   ├── database/       # Database engine and session management
│   ├── memory/         # Memory management module
│   ├── orchestrator/   # Sentinel orchestration and planning
│   ├── tools/          # Tool registry and execution
│   ├── automation/     # Automation module (planned)
│   ├── voice/          # Voice module (planned)
│   ├── vision/         # Vision module (planned)
│   ├── ai/             # AI inference module
│   ├── utils/          # Shared utilities
│   └── application.py  # FastAPI app factory
├── tests/              # Test suite
├── main.py             # Application entry point
├── requirements.txt
├── .env.example
└── README.md
```

## Architecture

The backend follows a layered architecture:

```
Routes (api/) → Services (services/) → Models (models/) → Database (database/)
                     ↓
               Schemas (schemas/) — request/response validation
```

- **Routes** handle HTTP requests and delegate to services
- **Services** contain business logic
- **Models** define database tables (SQLAlchemy)
- **Schemas** define API contracts (Pydantic)
- **Core** provides configuration and logging

## Environment Variables

| Variable       | Default                    | Description          |
|----------------|----------------------------|----------------------|
| `APP_NAME`     | `SentinelOS API`           | Application name     |
| `APP_VERSION`  | `1.0.0`                    | Application version  |
| `DEBUG`        | `false`                    | Debug mode           |
| `HOST`         | `127.0.0.1`                | Server host          |
| `PORT`         | `8000`                     | Server port          |
| `DATABASE_URL` | `sqlite:///./data/sentinel.db` | Database connection |
| `LOG_LEVEL`    | `INFO`                     | Logging level        |
| `AI_PROVIDER`  | `mock`                     | AI provider (mock, openai) |
| `AI_API_KEY`   | `None`                     | OpenAI API key (required for openai provider) |
| `AI_MODEL`     | `sentinel-mock-v1`         | AI model name (e.g., gpt-4o, gpt-6-astra) |
| `AI_REASONING_EFFORT` | `None`          | Reasoning effort for reasoning models (low, medium, high, xhigh, max) |

## AI Configuration

The backend supports multiple AI providers through a unified interface:

### Mock Provider (Default)
- No external API required
- Returns a canned response with the user's message
- Useful for development and testing

### OpenAI Provider
Set `AI_PROVIDER=openai` in your `.env` file:

```bash
AI_PROVIDER=openai
AI_API_KEY=your-openai-api-key
AI_MODEL=gpt-4o
```

### GPT-6 Astra Support
To use GPT-6 Astra with reasoning effort:

```bash
AI_PROVIDER=openai
AI_API_KEY=your-openai-api-key
AI_MODEL=gpt-6-astra
AI_REASONING_EFFORT=medium
```

Valid reasoning effort values: `low`, `medium`, `high`, `xhigh`, `max`

## Memory Subsystem (Phase 5)

The backend includes a secure, bounded memory subsystem for storing and retrieving user-specific information.

### Memory Architecture

The memory subsystem is organized into separate concerns:

```
app/memory/
├── base.py           # Memory protocols and interfaces
├── models.py         # Memory data models and types
├── db_models.py      # SQLAlchemy database model
├── repository.py     # Database operations
├── security.py       # Security validation and policies
├── service.py        # Business logic layer
└── short_term.py     # Short-term conversation memory
```

The architecture follows a clean separation of concerns:
- **base.py** — Protocol definitions for memory repositories and short-term memory
- **models.py** — In-memory data models and enums
- **db_models.py** — SQLAlchemy ORM model for persistent storage
- **repository.py** — Database operations implementation
- **security.py** — Security validation and policy enforcement
- **service.py** — Business logic layer coordinating operations
- **short_term.py** — In-memory bounded conversation history

**Controlled memory types (no arbitrary types allowed):**
- `preference` — User preferences (e.g., "I prefer dark mode")
- `fact` — User facts (e.g., "I work at a tech company")
- `context` — Contextual information

### Memory Security

The memory subsystem implements fail-closed security policies:

**Sensitive Data Detection:**
- Rejects content containing: password, api_key, secret, access token, token, credential, authorization header, bearer token, private key
- Deterministic pattern matching (case-insensitive)
- No sensitive content is logged or exposed in error messages

**Bounded Limits:**
- Maximum content length: 1000 characters (configurable)
- Maximum memories per user: 100 (configurable)
- Maximum recall results: 10 (configurable)
- Short-term conversation history: 20 messages (configurable)

**User Isolation:**
- Every memory belongs to a specific user
- All database queries are scoped to the authenticated user
- Cross-user access is prevented (returns 404 for inaccessible memories)

### Memory API

All memory endpoints require JWT authentication:

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/memory` | Create a new memory |
| GET | `/api/v1/memory` | List user's memories |
| GET | `/api/v1/memory/{id}` | Get specific memory |
| PUT | `/api/v1/memory/{id}` | Update memory |
| DELETE | `/api/v1/memory/{id}` | Delete memory |

### Memory Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `MEMORY_ENABLED` | `true` | Enable/disable memory subsystem |
| `MEMORY_MAX_CONTENT_LENGTH` | `1000` | Maximum memory content length |
| `MEMORY_MAX_PER_USER` | `100` | Maximum memories per user |
| `MEMORY_RECALL_LIMIT` | `10` | Maximum recall results |
| `MEMORY_SHORT_TERM_LIMIT` | `20` | Short-term conversation history limit |

### Short-term Memory

- Bounded conversation history per user
- Configurable maximum history size
- Automatic removal of oldest messages when limit exceeded
- User/session isolation
- Integrated with SentinelOrchestrator for conversation context

### Long-term Memory

- Persistent storage using SQLite (via SQLAlchemy)
- Soft deletion (inactive memories are not retrieved)
- Deterministic retrieval by creation date (newest first)
- Support for type filtering
- Bounded retrieval with configurable limits

### Orchestrator Integration

Memory is integrated into SentinelOrchestrator:

1. Recent conversation context is retrieved from short-term memory
2. Context is supplied to AIService (if available)
3. After response generation, conversation is updated in short-term memory
4. Memory failures do not block orchestration (fail-open for memory, fail-closed for security)

### What Phase 5 Does NOT Implement

Phase 5 intentionally does not include:
- Embeddings or vector search
- Semantic memory retrieval
- External memory services (Redis, MongoDB, Pinecone, Chroma, FAISS)
- Autonomous memory extraction
- Model-generated SQL or database commands
- Browser automation, computer control, screen control
- Vision, voice, or background agents
- Scheduling or MCP integration
- Frontend or UI

### Memory Testing

The test suite includes comprehensive memory tests:

- Memory abstraction and CRUD operations
- Security validation (sensitive data detection)
- Short-term memory behavior
- User isolation
- API endpoint testing
- Orchestrator integration
- Regression testing for existing functionality

Total test count: 203 tests (all passing)

## Testing

```bash
pytest
```

## License

See the root [LICENSE](../LICENSE).

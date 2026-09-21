# SentinelOS

Professional AI desktop application monorepo.

## Repository Structure

```
SentinelOS/
├── frontend/     # Electron + React + TypeScript desktop app
├── backend/      # API and AI services (planned)
├── docs/         # Project documentation
├── scripts/      # Build and deployment scripts
├── tests/        # Integration and E2E tests
├── README.md
├── LICENSE
└── .gitignore
```

## Getting Started

Install dependencies from the repository root:

```bash
npm install
```

All frontend scripts can be run from the root:

```bash
npm run dev        # Start Electron + Vite dev server
npm run build      # Production Electron build
npm run build:web  # Web-only production build
npm run preview    # Preview production build
npm run lint       # ESLint
npm run format     # Prettier
```

You can also run commands directly inside `frontend/`:

```bash
cd frontend
npm run dev
```

## Packages

| Package    | Description                                               |
| ---------- | --------------------------------------------------------- |
| `frontend` | Electron desktop UI — Dashboard, Chat, Memory, Settings   |
| `backend`  | FastAPI API server — health, version, and future services |

## AI Core

SentinelOS backend includes a provider-independent AI Core in `backend/app/ai/`.

### Architecture

The AI Core follows a layered architecture:

```
User Request
    ↓
POST /api/v1/ai/chat (authenticated endpoint)
    ↓
AIService (service layer)
    ↓
AIProvider abstraction (protocol)
    ↓
MockAIProvider or OpenAIProvider
    ↓
External LLM API or local mock
```

### Supported Providers

**Mock Provider** (default)

- No external API key required

- Safe for local development and testing

- Returns echo responses with conversation history context

- Active when `AI_PROVIDER=mock`

**OpenAI Provider**

- Requires valid OpenAI API key

- Uses official OpenAI Python SDK

- Supports modern OpenAI Responses API

- Supports GPT-6 Astra with configurable reasoning effort

- Active when `AI_PROVIDER=openai`

### Configuration

Configure AI providers in `backend/.env`:

```bash
# Provider selection: mock or openai
AI_PROVIDER=mock

# Required when using OpenAI provider
AI_API_KEY=your-openai-api-key-here

# Model name (e.g., gpt-4o, gpt-4o-mini, gpt-3.5-turbo, gpt-6-astra)
# For mock provider, any identifier works
AI_MODEL=sentinel-mock-v1

# Reasoning effort for models that support it (e.g., gpt-6-astra)
# Valid values: low, medium, high, xhigh, max
# Only used with AI_PROVIDER=openai
AI_REASONING_EFFORT=medium
```

**Important:** Never commit real API keys to the repository. The `.env` file is already ignored by git.

### GPT-6 Astra Support

SentinelOS supports GPT-6 Astra with configurable reasoning effort. To use GPT-6 Astra:

```bash
AI_PROVIDER=openai
AI_API_KEY=your-openai-api-key-here
AI_MODEL=gpt-6-astra
AI_REASONING_EFFORT=medium
```

Valid reasoning effort values:
- `low` - Minimal reasoning overhead
- `medium` - Balanced reasoning (recommended)
- `high` - Increased reasoning depth
- `xhigh` - Extended reasoning
- `max` - Maximum reasoning capability

The reasoning effort parameter is only passed to the OpenAI API when explicitly configured. The mock provider continues to work without this setting.

### Provider Selection Behavior

The system automatically selects the provider based on `AI_PROVIDER`:

- `AI_PROVIDER=mock` → Uses MockAIProvider (no API key needed)

- `AI_PROVIDER=openai` → Uses OpenAIProvider (requires `AI_API_KEY`)

- Any other value → Returns 503 Service Unavailable error

### API Usage

The AI chat endpoint requires authentication via JWT Bearer token:

```bash
# First, obtain a JWT token
curl -X POST "http://127.0.0.1:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d "{\"username\":\"admin\",\"password\":\"admin\"}"

# Then use the token to chat with AI
curl -X POST "http://127.0.0.1:8000/api/v1/ai/chat" \
  -H "Authorization: Bearer <JWT_TOKEN>" \
  -H "Content-Type: application/json" \
  -d "{\"message\":\"Hello Sentinel\"}"
```

Request body supports conversation history:

```json
{
  "message": "What's the weather?",
  "conversation_history": [
    {"role": "user", "content": "Hello"},
    {"role": "assistant", "content": "Hi! How can I help?"}
  ]
}
```

### Error Handling

The AI Core provides controlled error responses:

- **503 Service Unavailable**: Provider misconfigured or missing API key

- **502 Bad Gateway**: Provider request failed (API errors, network issues)

- **422 Unprocessable Entity**: Invalid request (empty message, malformed data)

- **401 Unauthorized**: Missing or invalid authentication token

### Testing

Run the complete test suite:

```bash
cd backend
python -m pytest
```

Tests cover:

- Phase 3: AI Core (42 tests)
- Phase 4A: Real AI Provider (38 tests)
- Phase 4B: Sentinel Orchestrator (70 tests)
- Phase 5: Memory System (60 tests)
- Phase 6: Tool System (74 tests)
- Phase 7: Vision System (48 tests)
- Phase 8A/8B: Voice System (76 tests)
- Phase 8C: Voice Hardware (12 tests)
- Phase 9: Computer-Use Foundation (70 tests)

**Total: 478 tests**

All tests use mocks/fakes - no real API calls are made.

## Voice System

Phase 8A introduces a secure, provider-independent Voice Foundation that allows SentinelOS to accept audio input and produce transcriptions, and synthesize speech from text.

### Architecture

The Voice System follows a layered architecture:

```
Audio Input
    ↓
POST /api/v1/voice/transcribe (authenticated endpoint)
    ↓
VoiceService
    ↓
Speech-to-Text Provider Abstraction
    ↓
Transcript
    ↓
Sentinel Orchestrator
    ↓
AI / Memory / Tools / Vision
    ↓
Response Text
    ↓
POST /api/v1/voice/synthesize (authenticated endpoint)
    ↓
VoiceService
    ↓
Text-to-Speech Provider Abstraction
    ↓
Audio Output
```

### Voice Providers

**Mock Providers** (default)

- No external API key required
- Safe for local development and testing
- Returns deterministic mock transcriptions and syntheses
- Active when `VOICE_STT_PROVIDER=mock` and `VOICE_TTS_PROVIDER=mock`

**OpenAI Provider** (production)

- Requires `OPENAI_API_KEY` in environment configuration
- Uses OpenAI Whisper API for speech-to-text
- Uses OpenAI TTS API for text-to-speech
- Active when `VOICE_STT_PROVIDER=openai` or `VOICE_TTS_PROVIDER=openai`
- Requires network access to OpenAI API

### Supported Audio Formats

The voice system accepts only safe, bounded audio formats:

- WAV
- MPEG/MP3
- WebM
- OGG

### Audio Validation

Strict audio validation ensures security:

- Supported MIME types only
- Maximum audio size: 10MB (configurable via `VOICE_MAX_AUDIO_SIZE`)
- Rejects arbitrary files, executables, and unsupported formats
- Safe in-memory processing (no permanent audio storage)

### Voice Operations

**Speech-to-Text:**

Voice providers return structured transcriptions containing:

- **text**: Transcribed speech
- **confidence**: Confidence values where appropriate
- **metadata**: Provider-specific metadata

**Text-to-Speech:**

Voice providers return structured audio output containing:

- **audio_data**: Synthesized audio bytes (None for mock provider)
- **mime_type**: Audio format (e.g., audio/wav)
- **metadata**: Provider-specific metadata

The schema is intentionally conservative and only claims capabilities actually provided by the underlying provider.

**IMPORTANT:** The MockSpeechToTextProvider and MockTextToSpeechProvider do NOT perform actual speech recognition or speech synthesis. They provide safe, deterministic mock responses for testing and development. The OpenAI providers perform real speech recognition (Whisper) and speech synthesis (TTS) when configured with a valid API key.

### Configuration

Configure voice providers in `backend/.env`:

```bash
# Provider selection: mock or openai
VOICE_STT_PROVIDER=mock
VOICE_TTS_PROVIDER=mock

# Model names
VOICE_STT_MODEL=sentinel-mock-stt-v1  # or whisper-1 for OpenAI
VOICE_TTS_MODEL=sentinel-mock-tts-v1  # or tts-1 for OpenAI
VOICE_TTS_VOICE=alloy  # OpenAI TTS voice (alloy, echo, fable, onyx, nova, shimmer)

# OpenAI API key (required for OpenAI providers)
OPENAI_API_KEY=your-openai-api-key-here

# Audio validation limits
VOICE_MAX_AUDIO_SIZE=10485760  # 10MB
```

### API Usage

The voice transcribe endpoint requires authentication via JWT Bearer token:

```bash
# First, obtain a JWT token
curl -X POST "http://127.0.0.1:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d "{\"username\":\"admin\",\"password\":\"admin\"}"

# Then use the token to transcribe audio
curl -X POST "http://127.0.0.1:8000/api/v1/voice/transcribe" \
  -H "Authorization: Bearer <JWT_TOKEN>" \
  -F "audio=@recording.wav"
```

The voice synthesize endpoint:

```bash
# Synthesize speech from text
curl -X POST "http://127.0.0.1:8000/api/v1/voice/synthesize" \
  -H "Authorization: Bearer <JWT_TOKEN>" \
  -F "text=Hello world"
```

The combined voice chat endpoint (Phase 8B):

```bash
# Combined: transcribe → orchestrate → synthesize
curl -X POST "http://127.0.0.1:8000/api/v1/voice/chat" \
  -H "Authorization: Bearer <JWT_TOKEN>" \
  -F "audio=@recording.wav"
```

This endpoint:
1. Transcribes audio to text
2. Processes the transcript through SentinelOrchestrator (AI/Memory/Tools/Vision)
3. Synthesizes the response to audio
4. Returns transcript, response text, and audio output

### Orchestrator Integration

Voice input reaches the AI/reasoning layer through the SentinelOrchestrator's process_voice_request method, which:

1. Accepts validated AudioInput
2. Calls VoiceService.transcribe()
3. Extracts transcript from transcription response
4. Processes transcript through existing orchestration pipeline
5. Returns AI response (synthesis available in later phases)

This is a dedicated observation-only path that does not bypass the orchestrator. Voice requests are treated as another interface into SentinelOS, preserving all existing tool execution, memory, and vision capabilities.

### Security Model

Phase 8B is **observation/input-output only**:

- Voice can TRANSCRIBE audio to text (real or mock)
- Voice can SYNTHESIZE text to audio (real or mock)
- Voice cannot ACT (no mouse, keyboard, or computer control)
- No eval(), exec(), shell execution, or arbitrary code execution
- No permanent audio storage
- No raw audio persistence in memory
- Audio processed in-memory only
- Authentication required for all voice requests
- API credentials never exposed in responses or logs

### Phase 8A Scope Limitations

Phase 8A does NOT include:

- Real speech recognition
- Real speech synthesis
- Microphone hardware integration
- Real-time audio streaming
- Wake word detection
- Continuous listening
- Computer control
- Browser automation
- Autonomous actions
- File deletion/modification
- Process control

These capabilities were added in Phase 8B.

### Phase 8B Scope Limitations

Phase 8B adds real voice providers but does NOT include:

- Microphone hardware integration
- Desktop microphone capture
- Speaker/audio playback at OS level
- Real-time audio streaming
- Wake word detection
- Continuous listening
- Computer control
- Browser automation
- Autonomous actions
- File deletion/modification
- Process control

These capabilities are reserved for later phases.

### Memory Compatibility

Voice transcriptions do NOT automatically create long-term memory:

- Voice conversations do not trigger memory creation
- Explicit "remember that..." behavior remains unchanged
- MemoryService.remember() remains the only long-term write path
- Raw audio is not stored in memory

### Tool System Compatibility

Voice is NOT an executable tool in Phase 8A:

- Voice remains an input-output capability
- Voice transcriptions can reach tool execution through orchestrator
- Existing Phase 6 tools remain unchanged
- Voice does not interfere with tool execution lifecycle

### Vision Compatibility

Voice and Vision remain separate interfaces in Phase 8A:

- Voice transcribes audio to text
- Vision analyzes images to structured observations
- Both interface through SentinelOrchestrator
- Future phases may enable multimodal voice+vision workflows

## Vision System

Phase 7 introduces a secure, provider-independent Vision & Screen Understanding layer that allows SentinelOS to accept images/screenshots and produce structured visual observations.

### Architecture

The Vision System follows a layered architecture:

```
Image/Screenshot
    ↓
POST /api/v1/vision/analyze (authenticated endpoint)
    ↓
VisionService
    ↓
Vision Provider Abstraction
    ↓
Structured Visual Observation
    ↓
Sentinel Orchestrator
    ↓
AI Response
```

### Vision Providers

**Mock Provider** (default)

- No external API key required
- Safe for local development and testing
- Returns deterministic structured observations
- Active when `VISION_PROVIDER=mock`

### Supported Image Formats

The vision system accepts only safe, bounded image formats:

- PNG
- JPEG/JPG
- WEBP

### Image Validation

Strict image validation ensures security:

- Supported MIME types only
- Maximum image size: 10MB (configurable via `VISION_MAX_IMAGE_SIZE`)
- Maximum dimensions: 4096x4096 (configurable via `VISION_MAX_DIMENSIONS`)
- Rejects arbitrary files, executables, and unsupported formats
- Safe in-memory processing (no permanent screenshot storage)

### Visual Observations

Vision providers return structured observations containing:

- **description**: High-level scene description
- **elements**: Detected UI/application elements
- **text**: Visible text/OCR-like observations
- **confidence**: Confidence values where appropriate
- **metadata**: Provider-specific metadata

The schema is intentionally conservative and only claims capabilities actually provided by the underlying provider.

**IMPORTANT:** The current MockVisionProvider does NOT perform actual image understanding, OCR, or object detection. It provides a safe, deterministic mock response for testing and development. Production vision-provider analysis (e.g., OpenAI Vision) remains a future provider capability.

### Configuration

Configure vision providers in `backend/.env`:

```bash
# Provider selection: mock
VISION_PROVIDER=mock

# Model name (for mock provider, any identifier works)
VISION_MODEL=sentinel-vision-mock-v1

# Image validation limits
VISION_MAX_IMAGE_SIZE=10485760  # 10MB
VISION_MAX_DIMENSIONS=4096       # 4096x4096
```

### API Usage

The vision analyze endpoint requires authentication via JWT Bearer token:

```bash
# First, obtain a JWT token
curl -X POST "http://127.0.0.1:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d "{\"username\":\"admin\",\"password\":\"admin\"}"

# Then use the token to analyze an image
curl -X POST "http://127.0.0.1:8000/api/v1/vision/analyze" \
  -H "Authorization: Bearer <JWT_TOKEN>" \
  -F "image=@screenshot.png" \
  -F "instruction=Describe this screen"
```

**Visual Reasoning Endpoint:**

POST /api/v1/vision/reason provides AI reasoning on visual observations, integrating the structured visual context with the AI response.

### Orchestrator Integration

Vision observations reach the AI/reasoning layer through the SentinelOrchestrator's process_visual_request method, which:

1. Accepts validated ImageInput
2. Calls VisionService.analyze_image()
3. Formats the VisualObservation for AI context
4. Passes structured visual context to AIService.generate_response()
5. Returns AI response incorporating visual understanding

This is a dedicated observation-only path that does not use the tool execution lifecycle.

### Security Model

Phase 7 is **observation-only**:

- Vision can OBSERVE images/screenshots
- Vision cannot ACT (no mouse, keyboard, or screen control)
- No eval(), exec(), shell execution, or arbitrary code execution
- No permanent screenshot storage
- No raw image persistence in memory
- Images processed in-memory only
- Authentication required for all vision requests

### Phase 7 Scope Limitations

Phase 7 does NOT include:

- Computer control
- Mouse control
- Keyboard control
- Screen clicking
- Browser automation
- Autonomous computer actions
- File deletion/modification
- Process control
- Scheduling
- Permanent screenshot storage
- Long-term visual memory

These capabilities are reserved for later phases.

### Memory Compatibility

Vision observations do NOT automatically create long-term memory:

- Image analysis does not trigger memory creation
- Explicit "remember that..." behavior remains unchanged
- MemoryService.remember() remains the only long-term write path
- Raw screenshots are not stored in memory

### Tool System Compatibility

Vision is NOT an executable tool in Phase 7:

- Vision remains an observation capability
- Vision observations can pass to the reasoning layer
- Existing Phase 6 tools remain unchanged
- Vision does not interfere with tool execution lifecycle

## Sentinel Orchestrator

SentinelOS backend includes a Sentinel Orchestrator in `backend/app/orchestrator/`.

### Architecture

The Sentinel Orchestrator provides intelligent request handling with tool execution:

```
User Request
    ↓
POST /api/v1/sentinel/chat (authenticated endpoint)
    ↓
SentinelOrchestrator
    ↓
Planner (intent classification)
    ↓
Tool Selection (deterministic + model-assisted foundation)
    ↓
ToolRegistry (tool validation and execution)
    ↓
ExecutionState (execution lifecycle)
    ↓
ToolVerifier (result verification)
    ↓
Response
```

### Intent Classification

The Orchestrator classifies requests into:
- **CONVERSATION**: General chat and greetings
- **QUESTION**: Information-seeking queries
- **TASK**: Action-oriented requests

### Tool System

Phase 6 introduces a controlled multi-tool system with safe built-in tools:

#### Available Tools

**SystemInfoTool** (READ_ONLY)
- Provides system information: OS, Python version, CPU count
- No filesystem access
- No sensitive data exposure

**CalculatorTool** (SAFE_COMPUTATION)
- Safe mathematical calculations: add, subtract, multiply, divide, power, percentage
- NO eval(), NO exec(), NO arbitrary code execution
- Bounded numeric inputs (±1 billion max, 1 nanometer min)
- Safe division-by-zero handling
- Rejects unsupported operations and malformed parameters

**DateTimeTool** (READ_ONLY)
- Current UTC date/time information
- Python stdlib only (datetime module)
- No external APIs or network calls
- Structured timezone information

**UnitConversionTool** (SAFE_COMPUTATION)
- Safe unit conversions for common measurements
- Categories: length, mass, temperature
- NO dynamic formulas, NO eval/exec
- Explicit conversion tables only
- Bounded numeric inputs
- Rejects unsupported units and incompatible categories

#### Tool Selection

Deterministic tool selection based on request patterns:
- "What's 25 times 8?" → calculator
- "What's today's date?" → datetime
- "Convert 5 km to meters" → unit_conversion
- "Show my system information" → system_info

#### Execution Lifecycle

Every tool execution follows the controlled lifecycle:

```
Plan → Validate → Execute → Observe → Verify → Respond
```

- **Plan**: Planner determines if tool is needed
- **Validate**: ToolRegistry validates tool selection and parameters
- **Execute**: Tool executes with validated parameters
- **Observe**: ExecutionState captures execution observation
- **Verify**: ToolVerifier validates result structure and safety
- **Respond**: Formatted response is returned

#### Security Controls

- All tools must be registered in ToolRegistry
- Unknown tools cannot execute
- Parameters are validated against tool schema
- Permission levels: READ_ONLY, SAFE_COMPUTATION
- Execution limits: MAX_EXECUTIONS = 3, MAX_REPLANS = 1
- Verification failure → execution fails closed
- No eval(), exec(), shell, or arbitrary code execution

#### Tool Permissions

Tools are classified by permission level:

- **READ_ONLY**: SystemInfoTool, DateTimeTool (informational only)
- **SAFE_COMPUTATION**: CalculatorTool, UnitConversionTool (bounded calculations)

Permissions are enforced during tool selection and execution.

### API Usage

The Sentinel chat endpoint requires authentication via JWT Bearer token:

```bash
# First, obtain a JWT token
curl -X POST "http://127.0.0.1:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d "{\"username\":\"admin\",\"password\":\"admin\"}"

# Then use the token to chat with Sentinel
curl -X POST "http://127.0.0.1:8000/api/v1/sentinel/chat" \
  -H "Authorization: Bearer <JWT_TOKEN>" \
  -H "Content-Type: application/json" \
  -d "{\"message\":\"What's today's date?\"}"
```

### Memory System

Phase 5 introduced a comprehensive memory system with:

**Short-term Memory**
- In-memory conversation history with bounded storage
- Configurable limit via MEMORY_SHORT_TERM_LIMIT (default: 20)
- Automatic eviction when limit exceeded
- User-isolated conversation histories

**Long-term Memory**
- Persistent SQLite storage
- Memory CRUD API with full security validation
- Memory types: preference, fact, context
- Sensitive data detection (passwords, API keys, secrets, tokens)
- Content length limits and per-user memory limits
- User isolation and authenticated user ownership

**Explicit Remember Requests**
- Deterministic detection of explicit "remember" requests
- Examples: "Remember that I prefer dark mode", "Remember my favorite language is Python"
- Normal conversation does NOT create long-term memory
- MemoryService.remember() enforces all security validations
- Controlled extraction of content from remember requests

### API Usage

The Memory API requires authentication:

```bash
# Create a memory
curl -X POST "http://127.0.0.1:8000/api/v1/memory" \
  -H "Authorization: Bearer <JWT_TOKEN>" \
  -H "Content-Type: application/json" \
  -d "{\"memory_type\":\"preference\",\"content\":\"I prefer dark mode\"}"

# List memories
curl -X GET "http://127.0.0.1:8000/api/v1/memory" \
  -H "Authorization: Bearer <JWT_TOKEN>"

# Get specific memory
curl -X GET "http://127.0.0.1:8000/api/v1/memory/{id}" \
  -H "Authorization: Bearer <JWT_TOKEN>"

# Update memory
curl -X PUT "http://127.0.0.1:8000/api/v1/memory/{id}" \
  -H "Authorization: Bearer <JWT_TOKEN>" \
  -H "Content-Type: application/json" \
  -d "{\"content\":\"I prefer light mode\"}"

# Delete memory
curl -X DELETE "http://127.0.0.1:8000/api/v1/memory/{id}" \
  -H "Authorization: Bearer <JWT_TOKEN>"
```

### Configuration

Configure memory settings in `backend/.env`:

```bash
# Memory feature flag
MEMORY_ENABLED=true

# Memory limits
MEMORY_MAX_CONTENT_LENGTH=1000
MEMORY_MAX_PER_USER=100
MEMORY_RECALL_LIMIT=10
MEMORY_SHORT_TERM_LIMIT=20
```

### Development

Start the backend server:

```bash
cd backend
python main.py
```

Access interactive API documentation at <http://127.0.0.1:8000/docs>.

### Security Notes

- API keys are never exposed in API responses, logs, or error messages

- JWT tokens are validated on all AI and Sentinel requests

- Memory system enforces user isolation and content validation

- All tools require registration and validation before execution

- Permission levels restrict tool capabilities

- No eval(), exec(), shell execution, or arbitrary code execution

- Execution limits prevent runaway tool execution

- Verification ensures tool results meet safety standards

### Phase 6 Scope Limitations

Phase 6 does NOT include:

- Browser automation
- Computer control
- Screen control
- Vision
- Voice
- Autonomous background agents
- Scheduling
- MCP (Model Context Protocol)
- Electron frontend integration
- Futuristic UI features

These capabilities are reserved for later phases.

### Phase 7 Scope Limitations

Phase 7 does NOT include:

- Computer control
- Mouse control
- Keyboard control
- Screen clicking
- Browser automation
- Autonomous computer actions
- File deletion/modification
- Process control
- Scheduling
- Permanent screenshot storage
- Long-term visual memory
- Voice

These capabilities are reserved for later phases.

### Phase 8A Scope Limitations

Phase 8A does NOT include:

- Real speech recognition
- Real speech synthesis
- Microphone hardware integration
- Real-time audio streaming
- Wake word detection
- Continuous listening
- Computer control
- Browser automation
- Autonomous actions
- File deletion/modification
- Process control

These capabilities are reserved for later phases.

### Testing

Run the complete test suite:

```bash
cd backend
python -m pytest
```

**Test Results:**

- **Total: 478 tests passed**
- **Collected: 478 items**
- **Passed: 478**
- **Failed: 0**
- **Skipped: 0**
- **Warnings: 24** (non-blocking, from external dependencies)

All tests use mocks/fakes - no real API calls are made.

## Phase 8C — Microphone, Speaker, and Voice Presence

Phase 8C adds a deliberately finite local voice-session path:

```
Microphone → speech/silence check → VoiceService (STT) → SentinelOrchestrator
→ VoiceService (TTS) → voice-presence processor → default speaker
```

The session state machine is `idle → listening → capturing → transcribing →
thinking → synthesizing → playing → idle`. A caller explicitly starts a session
and initiates one bounded capture; there is no wake word, streaming endpoint,
background worker, or always-listening loop. Any success or failure closes the
microphone and returns the session to `idle`.

Hardware is disabled by default (`VOICE_HARDWARE_ENABLED=false`) and automated
tests use in-memory fake microphone and speaker devices. When enabled, the
optional `sounddevice` and `soundfile` dependencies use the OS default input and
output devices. They must be installed along with a working local audio backend;
if unavailable, start or playback fails with a clear hardware error. No raw
microphone audio is written to disk.

Configure bounded capture with `VOICE_INPUT_SAMPLE_RATE`,
`VOICE_INPUT_CHANNELS`, `VOICE_MAX_RECORD_SECONDS`, `VOICE_SILENCE_THRESHOLD`,
and `VOICE_SILENCE_DURATION`. Output presence is intentionally restrained:
`VOICE_OUTPUT_GAIN`, `VOICE_PRE_SILENCE_MS`, and `VOICE_POST_SILENCE_MS` apply
only to PCM WAV, with clipping protection. Compressed TTS formats, including
MP3, are passed through unchanged to preserve the provider output.

`POST /api/v1/voice/session/start`, `POST /api/v1/voice/session/stop`, and
`GET /api/v1/voice/session/state` require authentication and provide explicit
session control. The existing Phase 8B `/api/v1/voice/chat` endpoint is
unchanged. This phase does not claim physical-device testing, wake-word support,
real-time streaming, autonomous operation, or audio persistence.

## Phase 9 — Controlled Computer-Use / Desktop Interaction Foundation

Phase 9 introduces a secure, controlled computer-use foundation that provides abstractions for screen capture, mouse control, and keyboard input with explicit permissions and confirmation requirements.

### Architecture

The Computer-Use System follows a layered architecture:

```
User Request
    ↓
POST /api/v1/computer/action (authenticated endpoint)
    ↓
ComputerService
    ↓
Permission Check → Confirmation Check → Action Execution
    ↓
Device Abstraction (Fake Devices)
    ↓
ComputerActionResult
```

### Capabilities

**Screen Capture**
- Fake screen capture returning synthetic image data
- Configurable max width/height limits
- Support for PNG, JPEG, WEBP formats
- Vision integration for screen analysis

**Mouse Control**
- Fake mouse movement with coordinate validation
- Fake mouse clicking (left, right, middle, double-click)
- Screen bounds checking
- No real mouse interaction

**Keyboard Control**
- Fake key press with character whitelisting
- Fake text input with length limits and character validation
- Control character rejection (except newline and tab)
- No real keyboard interaction

### Safety Architecture

**Granular Permissions**
- READ_SCREEN: Screen capture only
- MOVE_MOUSE: Mouse movement only
- CLICK_MOUSE: Mouse clicking
- TYPE_TEXT: Text input
- PRESS_KEY: Key press
- Permission levels: READ_ONLY, INTERACTIVE, DESTRUCTIVE

**Confirmation Requirements**
- screen_capture: No confirmation required
- mouse_move: No confirmation required
- mouse_click: Confirmation required (configurable)
- key_press: Confirmation required (configurable)
- text_input: Confirmation required (configurable)

**Action Limits**
- Maximum actions per request: 10 (configurable)
- Action timeout: 30 seconds (configurable)
- Screen dimension limits: 1920x1080 max (configurable)

**Input Validation**
- Coordinate bounds checking (screen width/height)
- Character whitelisting for keyboard input
- Text length limits (max 10,000 characters)
- Control character rejection
- Type validation for all parameters

**Fake Devices for Testing**
- FakeScreenCapture: Returns synthetic image data
- FakeMouseControl: Validates coordinates, no real movement
- FakeKeyboardControl: Validates keys/text, no real input
- Real device implementations reserved for future phases

### Integration

**ComputerUseTool**
- Registered in ToolRegistry as "computer_use"
- Permission level: SAFE_COMPUTATION
- Wraps ComputerService for tool execution
- Parameters: action_type, parameters, confirmation_granted

**ToolRegistry Integration**
- ComputerUseTool validates tool selection
- Parameters validated against tool schema
- Tool execution lifecycle: Plan → Validate → Execute → Observe → Verify → Respond

**SentinelOrchestrator Integration**
- process_computer_request() method for computer actions
- Builds ComputerAction with permissions and confirmation requirements
- Executes through ComputerService
- Returns OrchestrationResult with status (completed, awaiting_confirmation, failed)

**Execute → Observe → Verify Lifecycle**
- Execution: ComputerService.execute_action()
- Observation: ComputerActionResult with success, data, error
- Verification: Confirmation status and permission checks
- Response: Formatted result with confirmation status

**VisionService Integration**
- capture_and_analyze_screen() method in ComputerService
- Captures screen then analyzes through VisionService
- Converts image format to MIME type for vision provider
- Returns both capture data and vision observation
- Vision analysis failure does not block screen capture

### API Endpoints

**GET /api/v1/computer/state**
- Returns computer-use configuration state
- Requires authentication
- Shows enabled status, screen limits, action limits, confirmation settings

**POST /api/v1/computer/action**
- Executes computer actions with permission and confirmation checks
- Requires authentication
- Parameters: action_type, parameters, confirmation_granted
- Returns: success, action_type, data, error, requires_confirmation, confirmation_granted

**POST /api/v1/computer/screen**
- Dedicated screen capture endpoint
- Requires authentication
- Parameters: max_width, max_height, image_format
- Returns: success, action_type, data (image_data, width, height, format), error

### Configuration

Configure computer-use settings in `backend/.env`:

```bash
# Computer-use feature flag (disabled by default)
COMPUTER_USE_ENABLED=false

# Screen dimension limits
COMPUTER_SCREEN_MAX_WIDTH=1920
COMPUTER_SCREEN_MAX_HEIGHT=1080

# Action limits
COMPUTER_MAX_ACTIONS_PER_REQUEST=10
COMPUTER_ACTION_TIMEOUT=30

# Confirmation requirements
COMPUTER_REQUIRE_CONFIRMATION_FOR_CLICK=true
COMPUTER_REQUIRE_CONFIRMATION_FOR_TEXT=true
COMPUTER_REQUIRE_CONFIRMATION_FOR_KEYPRESS=true
```

### Security Restrictions

Phase 9 enforces strict security controls:

**No Dangerous Functions**
- No eval() in computer-use code
- No exec() in computer-use code
- No subprocess imports
- No os.system calls
- No shell=True execution
- No dynamic imports (__import__, importlib)

**No Hardware Interaction**
- Fake devices only in Phase 9
- No real screen capture
- No real mouse control
- No real keyboard control
- Real device implementations are placeholders returning errors

**No Filesystem Operations**
- No file reading
- No file writing
- No file deletion/modification
- No directory traversal

**No Process Control**
- No process creation
- No process termination
- No privilege escalation
- No credential access

**Input Validation**
- All parameters validated before processing
- Coordinate bounds checking
- Character whitelisting
- Type validation
- Length limits

**Authentication Required**
- All API endpoints require JWT authentication
- Permission checks enforced
- Confirmation requirements enforced
- Action limits enforced

### Phase 9 Scope Limitations

Phase 9 does NOT include:

- Real screen capture (RealScreenCapture is placeholder)
- Real mouse control (RealMouseControl is placeholder)
- Real keyboard control (RealKeyboardControl is placeholder)
- Autonomous computer control
- Browser automation
- File deletion/modification
- Process control
- Scheduling
- Privilege escalation
- Credential access
- Real-time screen streaming
- Background computer operations

These capabilities are reserved for future phases.

### Testing

**Phase 9 Test Results:**
- **Total: 70 tests passed**
- **Passed: 70**
- **Failed: 0**
- **Skipped: 0**
- **Warnings: 1** (non-blocking, from external dependencies)

All Phase 9 tests use fake devices - no real hardware interaction.

## Phase 10 — Bounded Autonomous Workflow Engine

Phase 10 introduces a controlled workflow engine that allows Sentinel to receive user objectives, create bounded multi-step plans, execute steps using existing tools/computer capabilities, observe results, verify each step, recover from bounded failures, and produce final results.

### Architecture

The Workflow System follows a bounded state machine architecture:

```
User Goal
    ↓
WorkflowPlanner (plan generation)
    ↓
WorkflowService (creation and validation)
    ↓
WorkflowExecutor (step-by-step execution)
    ↓
Execute → Observe → Verify → Next Step / Retry / Replan / Fail
    ↓
Terminal State (COMPLETED / FAILED / CANCELLED / TIMED_OUT)
```

### Workflow Domain Model

**Workflow**
- workflow_id: Unique identifier
- user_id: User ownership for access control
- goal: User's objective
- status: Current workflow state (explicit finite states)
- steps: List of workflow steps
- current_step_index: Current execution position
- retry_count: Total retry attempts
- replan_count: Total replan attempts
- observations: Execution observations
- final_result: Final output
- tool_call_count: Total tool calls made

**WorkflowStep**
- step_id: Unique step identifier
- description: Step description
- tool_name: Tool to execute (or None for conversation)
- parameters: Tool parameters
- status: Step state (PENDING, VALIDATING, EXECUTING, OBSERVING, VERIFYING, COMPLETED, FAILED, SKIPPED)
- retry_count: Step retry attempts
- observation: Execution result
- verification_result: Verification pass/fail
- error: Error message if failed
- requires_confirmation: Whether step requires confirmation
- confirmation_granted: Whether confirmation was granted

**WorkflowObservation**
- step_id: Associated step
- result: Execution result
- timestamp: Observation time
- metadata: Additional metadata

### Workflow State Machine

Explicit finite states with validated transitions:

**WorkflowStatus:**
- CREATED → PLANNING → VALIDATING → READY → EXECUTING → OBSERVING → VERIFYING → READY (next step) / COMPLETED (all done) / REPLANNING (on failure)
- EXECUTING → OBSERVING → VERIFYING → READY / COMPLETED / REPLANNING / FAILED
- READY → WAITING_CONFIRMATION (if confirmation required)
- WAITING_CONFIRMATION → READY (on confirmation) / CANCELLED (on rejection)
- Terminal states: COMPLETED, FAILED, CANCELLED, TIMED_OUT

All state transitions are validated through WorkflowState.validate_transition().

### Hard Workflow Limits

Configuration-driven safety limits enforced at runtime:

**Configuration Limits:**
- WORKFLOW_ENABLED: Feature flag (default: False)
- WORKFLOW_MAX_STEPS: Maximum steps per workflow (default: 10)
- WORKFLOW_MAX_RETRIES_PER_STEP: Maximum retries per step (default: 2)
- WORKFLOW_MAX_REPLANS: Maximum replan attempts (default: 1)
- WORKFLOW_MAX_DURATION: Maximum workflow duration in seconds (default: 300)
- WORKFLOW_MAX_TOOL_CALLS: Maximum tool calls per workflow (default: 20)
- WORKFLOW_REQUIRE_CONFIRMATION_FOR_COMPUTER_ACTIONS: Confirmation requirement (default: True)

**Runtime Enforcement:**
- Every limit is checked before execution
- WorkflowLimits.validate_step_count()
- WorkflowLimits.validate_retry_count()
- WorkflowLimits.validate_replan_count()
- WorkflowLimits.validate_tool_call_count()
- WorkflowLimits.validate_duration()
- Violations raise WorkflowValidationError

### Workflow Planning

**WorkflowPlanner** generates bounded plans from user goals:

**Deterministic Planning (Phase 10):**
- Pattern-based planning for known tool operations
- Calculator operations → calculator tool
- System information → system_info tool
- Date/time operations → datetime tool
- Unit conversion → unit_conversion tool
- Conversational requests → conversation-only steps

**Plan Validation:**
- Step count checked against WORKFLOW_MAX_STEPS
- Each step validated against tool registry
- Tool existence checked
- Tool parameters validated
- Permission levels verified
- Security checks for dangerous keywords
- AI-generated plans treated as untrusted input

**Security Validation:**
- Dangerous keyword detection: eval, exec, subprocess, os.system, shell, powershell, cmd, import, __import__, compile, open, write, delete, remove, rmdir, rm -rf
- Allowed tools only: calculator, system_info, datetime, unit_conversion, computer_use
- Parameter content validation
- Invalid plans fail closed

### Workflow Execution

**WorkflowExecutor** executes steps one at a time:

**Execution Flow:**
1. Validate workflow state (can_execute)
2. Validate workflow limits (step count, tool calls, duration)
3. Validate step (retry limit, tool existence)
4. Check confirmation requirement
5. Execute step (conversation or tool)
6. Capture observation
7. Verify result
8. Mark step success/failure
9. Continue, retry, replan, or terminate

**Tool Execution:**
- Conversation steps: No tool execution, tool_call_count not incremented
- Tool steps: Execute through ToolRegistry, tool_call_count incremented
- Computer steps: Execute through ComputerService with permission/confirmation checks

**Execute → Observe → Verify Integration:**
- Reuses existing Phase 4B.4 execution lifecycle
- Workflow engine operates ABOVE existing mechanisms
- ComputerService respects Phase 9 permission/confirmation system
- ToolRegistry respects Phase 6 tool validation

### Workflow Verification

**WorkflowVerifier** verifies step results:

**Deterministic Verification (Phase 10):**
- Calculator: Check result is numeric (data.result field)
- System Info: Check result contains expected fields (cpu, memory, disk, os, hostname)
- DateTime: Check result contains date/time fields (date, time, timestamp, iso)
- Unit Conversion: Check result contains conversion fields (value, from_unit, to_unit, result)
- Computer Use: Check action executed successfully
- Conversation: Automatically verified

**Verification Philosophy:**
- "action executed successfully" ≠ "goal achieved"
- Explicit verification for each tool type
- Future phases may add semantic verification through VisionService
- Verification failure → step fails → retry/replan/terminate

### Retry and Replanning

**Bounded Recovery:**

**Retry Behavior:**
- Step failure → check retry limit (WORKFLOW_MAX_RETRIES_PER_STEP)
- If retry allowed → increment retry_count, reset step to PENDING
- If retry exhausted → attempt replan
- Maximum 2 retries per step (configurable)

**Replanning Behavior:**
- Retry exhausted → check replan limit (WORKFLOW_MAX_REPLANS)
- If replan allowed → generate new plan from same goal
- Increment replan_count
- Maximum 1 replan per workflow (configurable)
- Replan exhausted → terminate with FAILED

**Termination Guarantees:**
- Workflows always terminate due to hard bounds
- No infinite retry loops
- No infinite replan loops
- No recursive workflow creation
- Duration limit ensures eventual timeout

### Confirmation Gates

**Computer Action Confirmation:**
- Computer actions respect Phase 9 confirmation requirements
- If step requires confirmation → workflow.status = WAITING_CONFIRMATION
- Workflow pauses, does not auto-approve
- POST /api/v1/workflows/{id}/confirm to grant confirmation
- Confirmation rejection → workflow.status = CANCELLED

**API Integration:**
- Confirmation endpoint requires authentication
- User isolation enforced
- Only workflow owner can confirm steps
- Clean abstraction for resuming approved actions

### Cancellation

**Explicit Cancellation:**
- POST /api/v1/workflows/{id}/cancel
- Stops further step execution
- Prevents additional retries
- Prevents additional replanning
- workflow.status = CANCELLED
- Preserves execution history

**Cancellation Validity:**
- Cannot cancel terminal states (COMPLETED, FAILED, CANCELLED, TIMED_OUT)
- WorkflowState.validate_transition() enforced
- No background workers or uncontrolled threads

### API Endpoints

**POST /api/v1/workflows**
- Create a new workflow from a user goal
- Requires authentication
- Returns workflow with planned steps
- WORKFLOW_ENABLED must be True

**GET /api/v1/workflows/{workflow_id}**
- Get workflow by ID
- Requires authentication
- User isolation enforced
- Returns complete workflow state

**POST /api/v1/workflows/{workflow_id}/execute**
- Execute workflow step by step
- Requires authentication
- User isolation enforced
- Returns updated workflow state

**POST /api/v1/workflows/{workflow_id}/cancel**
- Cancel a workflow
- Requires authentication
- User isolation enforced
- Returns cancelled workflow

**POST /api/v1/workflows/{workflow_id}/confirm**
- Grant confirmation for a step
- Requires authentication
- Parameters: step_id
- User isolation enforced
- Returns workflow ready to resume

**POST /api/v1/workflows/{workflow_id}/resume**
- Resume workflow after confirmation
- Requires authentication
- User isolation enforced
- Continues execution from current step

### Memory Integration

**No Second Memory System:**
- Workflow state separate from existing MemoryService
- Workflow execution history not automatically written to long-term memory
- MemoryService.remember() remains the only long-term write path
- Short-term memory for conversation context only

**Sensitive Data Protection:**
- Workflow parameters not stored in memory
- Workflow observations not stored in memory
- Preserves existing sensitive-data rejection behavior
- No passwords, API keys, tokens, credentials stored

### Persistence

**In-Memory Storage (Phase 10):**
- Workflow state stored in WorkflowService._workflows dict
- No database persistence in Phase 10
- Clear limitation documented
- Future phases may add database persistence with user ownership enforcement

**User Isolation:**
- WorkflowService.get_workflow() enforces user_id matching
- WorkflowService.list_workflows() filters by user_id
- API endpoints enforce authentication
- Users cannot access other users' workflows

### Security Requirements

**Phase 10 Security Audit:**

**No Dangerous Functions:**
- No eval() in workflow code
- No exec() in workflow code
- No subprocess imports
- No os.system calls
- No shell=True execution
- No PowerShell execution
- No cmd.exe execution
- No arbitrary shell commands
- No arbitrary Python execution
- No arbitrary imports from model output

**No Filesystem Operations:**
- No arbitrary filesystem writes
- No arbitrary filesystem deletion
- No directory traversal
- No file reading from model output

**No Process Control:**
- No process termination
- No registry modification
- No privilege escalation
- No credential extraction
- No browser password extraction

**Network Safety:**
- No uncontrolled network requests
- Model output cannot trigger network calls
- All external calls through existing AIService/ToolRegistry

**Termination Guarantees:**
- No infinite loops
- No unbounded recursion
- No autonomous background workers
- Duration limit enforced
- Step limit enforced
- Tool call limit enforced

**AI Output Safety:**
- AI-generated plans treated as untrusted input
- Every step validated before execution
- Tool names checked against whitelist
- Parameters validated against schema
- Security checks on parameter content
- Invalid plans fail closed

### Testing

**Phase 10 Test Results:**
- **Total: 75 tests passed**
- **Phase 10 tests: 75**
- **Passed: 75**
- **Failed: 0**
- **Skipped: 0**
- **Warnings: 168** (non-blocking, from external dependencies)

**Test Coverage:**
- Workflow domain models (8 tests)
- Workflow state machine (7 tests)
- Workflow limits enforcement (14 tests)
- Workflow planner (10 tests)
- Workflow verifier (6 tests)
- Workflow executor (10 tests)
- Workflow service (10 tests)
- Security regression tests (5 tests)
- User isolation tests
- Tool integration tests
- Computer integration tests
- Vision compatibility tests
- Memory compatibility tests
- Execute → Observe → Verify integration tests

**Complete Backend Test Suite:**
- **Total: 553 tests passed**
- **Passed: 553**
- **Failed: 0**
- **Skipped: 0**
- **Warnings: 191** (non-blocking, from external dependencies)

All Phase 1–9 tests continue passing without regression.

### Configuration

Configure workflow settings in `backend/.env`:

```bash
# Workflow feature flag (disabled by default)
WORKFLOW_ENABLED=false

# Workflow limits
WORKFLOW_MAX_STEPS=10
WORKFLOW_MAX_RETRIES_PER_STEP=2
WORKFLOW_MAX_REPLANS=1
WORKFLOW_MAX_DURATION=300
WORKFLOW_MAX_TOOL_CALLS=20
WORKFLOW_REQUIRE_CONFIRMATION_FOR_COMPUTER_ACTIONS=true
```

### Phase 10 Scope Limitations

Phase 10 does NOT include:

- Database persistence (in-memory only)
- AI-assisted planning (deterministic only)
- Semantic verification (deterministic only)
- Real-time workflow monitoring
- Background workflow workers
- Distributed workflow execution
- Workflow templates
- Workflow scheduling
- Recursive workflows
- Unbounded autonomy

These capabilities are reserved for future phases.

### Current Limitations

- In-memory workflow storage (not persistent across restarts)
- Deterministic planning only (no AI-assisted planning)
- Basic verification only (no semantic goal verification)
- No workflow templates or reusable plans
- No workflow scheduling or automation
- No real-time workflow monitoring dashboard
- No distributed workflow execution

## License

See [LICENSE](LICENSE).

See [LICENSE](LICENSE).

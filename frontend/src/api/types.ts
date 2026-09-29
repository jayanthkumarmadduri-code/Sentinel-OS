/**
 * API Request/Response Types
 * These types mirror the backend Pydantic schemas
 */

// ============ Authentication ============

export interface LoginRequest {
  username: string;
  password: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export interface CurrentUserResponse {
  id: number;
  username: string;
  created_at: string;
}

// ============ AI ============

export interface AIChatRequest {
  message: string;
  conversation_history?: Array<{ role: string; content: string }>;
}

export interface AIChatResponse {
  response: string;
  provider: string;
  model: string;
}

// ============ Sentinel ============

export interface SentinelChatRequest {
  message: string;
}

export interface SentinelChatResponse {
  response: string;
  intent: string;
  requires_tool: boolean;
  tool_name: string | null;
  status: string;
}

// ============ Memory ============

export interface MemoryCreateRequest {
  memory_type: 'preference' | 'fact' | 'context' | 'instruction';
  content: string;
}

export interface MemoryUpdateRequest {
  memory_type?: 'preference' | 'fact' | 'context' | 'instruction';
  content?: string;
}

export interface MemoryResponse {
  id: number;
  user_id: number;
  memory_type: string;
  content: string;
  created_at: string;
  updated_at: string;
}

export interface MemoryListResponse {
  memories: MemoryResponse[];
  count: number;
}

// ============ Vision ============

export interface VisionAnalyzeResponse {
  observation: {
    description: string;
    elements: Array<{ type: string; description: string }>;
    text: string[];
    confidence: number;
    metadata: Record<string, unknown>;
  };
  provider: string;
  model: string;
}

// ============ Voice ============

export interface VoiceTranscribeResponse {
  transcript: {
    text: string;
    confidence?: number;
    metadata: Record<string, unknown>;
  };
  provider: string;
  model: string;
}

export interface VoiceSynthesizeResponse {
  audio_output: {
    audio_data: string | null;
    mime_type: string;
    metadata: Record<string, unknown>;
  };
  provider: string;
  model: string;
}

export interface VoiceChatResponse {
  transcript: string;
  response: string;
  audio_output: {
    audio_data: string | null;
    mime_type: string;
    metadata: Record<string, unknown>;
  };
  stt_provider: string;
  stt_model: string;
  tts_provider: string;
  tts_model: string;
  orchestrator_status: string;
}

export interface VoiceSessionState {
  state: string;
  hardware_enabled: boolean;
}

// ============ Computer ============

export interface ComputerStateResponse {
  enabled: boolean;
  screen_max_width: number;
  screen_max_height: number;
  max_actions_per_request: number;
  action_timeout: number;
  require_confirmation_for_click: boolean;
  require_confirmation_for_text: boolean;
  require_confirmation_for_keypress: boolean;
}

export interface ComputerActionResponse {
  success: boolean;
  action_type: string;
  data: Record<string, unknown> | null;
  error: string | null;
  requires_confirmation: boolean;
  confirmation_granted: boolean;
  /**
   * Phase 12B: server-bound confirmation id for gated actions. Present only
   * when requires_confirmation is true; absent on denials (Phase 12C).
   */
  confirmation_id?: string;
}

// ============ Workflows ============

export interface WorkflowCreateRequest {
  goal: string;
}

export interface WorkflowConfirmRequest {
  step_id: string;
  /**
   * Phase 12B: server-bound confirmation id. Required by the backend for
   * confirmation-gated steps; the request never carries action parameters.
   */
  confirmation_id: string;
}

export interface WorkflowStepResponse {
  step_id: string;
  description: string;
  tool_name: string | null;
  parameters: Record<string, unknown> | null;
  status: string;
  retry_count: number;
  observation: Record<string, unknown> | null;
  verification_result: boolean | null;
  error: string | null;
  requires_confirmation: boolean;
  confirmation_granted: boolean;
  /**
   * Phase 12B: server-bound confirmation id, set while the step pauses in
   * waiting_confirmation; consumed at the confirm endpoint.
   */
  confirmation_id: string | null;
}

export interface WorkflowObservationResponse {
  step_id: string;
  result: Record<string, unknown>;
  timestamp: string;
  metadata: Record<string, unknown>;
}

export interface WorkflowResponse {
  workflow_id: string;
  user_id: number;
  goal: string;
  status: string;
  steps: WorkflowStepResponse[];
  current_step_index: number;
  created_at: string;
  updated_at: string;
  retry_count: number;
  replan_count: number;
  observations: WorkflowObservationResponse[];
  final_result: Record<string, unknown> | null;
  failure_reason: string | null;
  tool_call_count: number;
}

// ============ Health ============

export interface HealthResponse {
  status: string;
  version: string;
  database: string;
}

// ============ Version ============

export interface VersionResponse {
  version: string;
  name: string;
}

// ============ User ============

export interface UserCreate {
  username: string;
  password: string;
}

export interface UserResponse {
  id: number;
  username: string;
  created_at: string;
}

// ============ Common ============

export interface ApiError {
  detail: string;
  status?: number;
}

export class NetworkError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'NetworkError';
  }
}

export class TimeoutError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'TimeoutError';
  }
}

export class AuthenticationError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'AuthenticationError';
  }
}

export class ValidationError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'ValidationError';
  }
}

export class ApiServerError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'ApiServerError';
  }
}

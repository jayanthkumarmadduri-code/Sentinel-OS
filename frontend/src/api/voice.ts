/**
 * Voice API
 */

import { getApiClient } from './client';
import type {
  VoiceTranscribeResponse,
  VoiceSynthesizeResponse,
  VoiceChatResponse,
  VoiceSessionState,
} from './types';

export const voiceApi = {
  /**
   * Transcribe audio to text
   */
  async transcribe(audioFile: File): Promise<VoiceTranscribeResponse> {
    const client = getApiClient();
    const formData = new FormData();
    formData.append('audio', audioFile);
    return client.upload<VoiceTranscribeResponse>('/voice/transcribe', formData);
  },

  /**
   * Synthesize text to speech
   */
  async synthesize(text: string): Promise<VoiceSynthesizeResponse> {
    const client = getApiClient();
    const formData = new FormData();
    formData.append('text', text);
    return client.upload<VoiceSynthesizeResponse>('/voice/synthesize', formData);
  },

  /**
   * Combined voice chat: transcribe → orchestrate → synthesize
   */
  async chat(audioFile: File): Promise<VoiceChatResponse> {
    const client = getApiClient();
    const formData = new FormData();
    formData.append('audio', audioFile);
    return client.upload<VoiceChatResponse>('/voice/chat', formData);
  },

  /**
   * Start a voice session
   */
  async startSession(): Promise<VoiceSessionState> {
    const client = getApiClient();
    return client.post<VoiceSessionState>('/voice/session/start', {});
  },

  /**
   * Stop the current voice session
   */
  async stopSession(): Promise<VoiceSessionState> {
    const client = getApiClient();
    return client.post<VoiceSessionState>('/voice/session/stop', {});
  },

  /**
   * Get current voice session state
   */
  async getSessionState(): Promise<VoiceSessionState> {
    const client = getApiClient();
    return client.get<VoiceSessionState>('/voice/session/state');
  },
};

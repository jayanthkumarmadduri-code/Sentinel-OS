# Phase 11C: Sentinel Voice Presence Implementation Plan

## Overview
Implement a voice presence loop where Sentinel synthesizes audio responses after generating text. The target lifecycle is:  ->  ->  ->  -> .

## Requirements
- Integration of  for Text-to-Speech (TTS).
- A new playback hook  for managing HTMLAudioElement and base64 audio.
- Voice state management in  with visual indicators and a stop mechanism.
- A toggle in  to enable/disable voice presence.
- Graceful error handling where TTS failures do not disrupt the text chat experience.

## Implementation Details

### 1. Create `frontend/src/hooks/useVoicePlayback.ts`
Create a custom hook to encapsulate audio playback logic.
- **State**: Manage the  instance.
- **Method `play(base64: string, mime: string, onEnded?: () => void)`**:
    - Convert base64 string to a Blob using the provided mime type.
    - Create an ObjectURL using `URL.createObjectURL(blob)`.
    - Set `audio.src`, handle the `onended` event to trigger `onEnded` and cleanup.
    - Call `audio.play()` and return the promise.
    - Ensure `URL.revokeObjectURL` is called after playback or on stop.
- **Method `stop()`**:
    - Pause the audio.
    - Reset `src` to empty.
    - Call `URL.revokeObjectURL` if an active URL exists.

### 2. Update `frontend/src/pages/Chat.tsx`
- **New State**:
    - `voiceEnabled`: boolean (stored in localStorage for persistence).
    - `voiceState`: 'IDLE' | 'SPEAKING' | 'ERROR'.
- **Logic Update in `handleSend`**:
    - Maintain existing text response flow.
    - Once the assistant message is added to the conversation (RESPONDING phase complete):
        - If `voiceEnabled` is true:
            - Call `voiceApi.synthesize(response.response)`.
            - On success:
                - Use `voicePlayback.play(data.audio_output.audio_data, data.audio_output.mime_type, () => setVoiceState('IDLE'))`.
                - Set `voiceState` to 'SPEAKING' only after `play()` promise resolves.
            - On failure:
                - Set `voiceState` to 'ERROR' (temporarily).
                - Log error but do not show a blocking alert.
- **UI Integration**:
    - **Status Bar**:
        - Add "Sentinel Speaking..." indicator when `voiceState === 'SPEAKING'`.
        - Add a "Stop" button (visible only when `voiceState === 'SPEAKING'`) that calls `voicePlayback.stop()` and sets state to 'IDLE'.
    - **Voice Toggle**: Pass `voiceEnabled` and `setVoiceEnabled` to `InputBar`.

### 3. Update `frontend/src/components/chat/InputBar.tsx`
- **UI Addition**:
    - Add a toggle switch or button for "Voice Presence".
    - Use a consistent Sentinel theme style (e.g., a ghost button with a `Volume2` or `VolumeX` icon from lucide-react).
    - Connect the toggle to the `voiceEnabled` prop.

### 4. Error Handling & Edge Cases
- **TTS Failure**: Wrap `voiceApi.synthesize` and `playback.play` in try-catch blocks. Ensure the user still sees the text response.
- **Interruption**: If a new message is sent while Sentinel is speaking, call `stop()` on the previous audio before starting the new synthesis.
- **Browser Autoplay**: Handle potential autoplay blocks by ensuring playback is triggered by a user action (the "Send" click).

## Verification Plan
1. **End-to-End Loop**:
    - Enable Voice Presence -> Send Message -> Verify "Processing" (THINKING) -> Verify Text appears (RESPONDING) -> Verify "Sentinel Speaking..." appears and audio plays (SPEAKING) -> Verify return to "Idle" (IDLE).
2. **Controls**:
    - Verify "Stop" button immediately kills audio and resets state.
    - Verify toggle persists across page refreshes.
3. **Robustness**:
    - Simulate API failure for `/voice/synthesize` and verify chat still works.
    - Send messages in rapid succession to verify audio interruption.
4. **Regression**:
    - Run backend test suite to ensure no regressions in voice API endpoints.

## Critical Files
- `frontend/src/hooks/useVoicePlayback.ts` (New)
- `frontend/src/pages/Chat.tsx`
- `frontend/src/components/chat/InputBar.tsx`
- `frontend/src/api/voice.ts`

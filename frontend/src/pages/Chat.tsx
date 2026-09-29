import { useState, useRef, useEffect } from 'react';
import { Plus, Activity, Square } from 'lucide-react';
import { ChatWindow } from '@/components/chat/ChatWindow';
import { InputBar } from '@/components/chat/InputBar';
import { Error as ErrorState } from '@/components/ui/Error';
import { SentinelOrb, type OrbState } from '@/components/chat/SentinelOrb';
import { SentinelHUD } from '@/components/hud/SentinelHUD';
import { sentinelApi } from '@/api/sentinel';
import { voiceApi } from '@/api/voice';
import { workflowsApi } from '@/api/workflows';
import { computerApi } from '@/api/computer';
import { useVoicePlayback } from '@/hooks/useVoicePlayback';
import type { Conversation, Message } from '@/types';

const QUICK_COMMANDS = [
  "What's my system status?",
  "Remember that I prefer dark mode.",
  "Convert 10 km to miles.",
  "What can you do?",
];

export function ChatPage() {
  const [conversations, setConversations] = useState<Conversation[]>([
    {
      id: 'conv-1',
      title: 'New Conversation',
      messages: [],
      updatedAt: new Date().toISOString(),
    },
  ]);
  const [activeId, setActiveId] = useState(conversations[0]?.id ?? '');
  const [isProcessing, setIsProcessing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [backendStatus, setBackendStatus] = useState<'online' | 'offline' | 'checking'>('checking');
  const [voiceEnabled, setVoiceEnabled] = useState(() => {
    if (typeof window !== 'undefined') {
      return localStorage.getItem('sentinel-voice-enabled') === 'true';
    }
    return false;
  });
  const [activeWorkflowId] = useState<string | null>(null);
  // Phase 12E: server-bound computer confirmation (Phase 12B backend contract).
  // A gated action response carries a confirmation_id; execution happens only
  // through confirm/deny of that id — never by re-POSTing the action.
  const [pendingComputerConfirmation, setPendingComputerConfirmation] = useState<{
    confirmationId: string;
    actionType: string;
  } | null>(null);
  const [computerPermissionDenied, setComputerPermissionDenied] = useState<string | null>(null);
  const [visionObservation] = useState<string | null>(null);
  const [visionStatus] = useState<'idle' | 'analyzing' | 'success' | 'error'>('idle');
  const [visionMetadata] = useState<{ provider: string; model: string } | null>(null);
  const [visionError] = useState<string | null>(null);
  const [voiceState, setVoiceState] = useState<'IDLE' | 'SPEAKING' | 'ERROR'>('IDLE');
  const prefersReducedMotion = typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const chatEndRef = useRef<HTMLDivElement>(null);
  const { play, stop } = useVoicePlayback();

  const activeConversation = conversations.find((c) => c.id === activeId);

  // Auto-scroll to bottom when new messages arrive
  useEffect(() => {
    if (chatEndRef.current) {
      chatEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [activeConversation?.messages.length]);

  useEffect(() => {
    localStorage.setItem('sentinel-voice-enabled', String(voiceEnabled));
  }, [voiceEnabled]);

  // Check backend status
  useEffect(() => {
    const checkBackendStatus = async () => {
      try {
        const { online } = await sentinelApi.checkHealth();
        setBackendStatus(online ? 'online' : 'offline');
      } catch {
        setBackendStatus('offline');
      }
    };

    checkBackendStatus();
    const interval = setInterval(checkBackendStatus, 30000); // Check every 30 seconds
    return () => clearInterval(interval);
  }, []);

  const handleSend = async (content: string) => {
    if (isProcessing) return;

    setError(null);
    const messageId = `msg-${Date.now()}`;
    const userMessage: Message = {
      id: messageId,
      role: 'user',
      content,
      timestamp: new Date().toISOString(),
      state: 'idle',
    };

    // Add placeholder thinking message
    const thinkingMessageId = `msg-thinking-${Date.now()}`;
    const thinkingMessage: Message = {
      id: thinkingMessageId,
      role: 'assistant',
      content: '',
      timestamp: new Date().toISOString(),
      state: 'thinking',
    };

    setConversations((prev) =>
      prev.map((conv) =>
        conv.id === activeId
          ? {
              ...conv,
              messages: [...conv.messages, userMessage, thinkingMessage],
              updatedAt: userMessage.timestamp
            }
          : conv,
      ),
    );

    setIsProcessing(true);

    try {
      const response = await sentinelApi.chat({ message: content });

      const assistantMessage: Message = {
        id: `msg-${Date.now() + 1}`,
        role: 'assistant',
        content: response.response,
        timestamp: new Date().toISOString(),
        state: 'idle',
        metadata: {
          intent: response.intent,
          requires_tool: response.requires_tool,
          tool_name: response.tool_name,
          status: response.status,
        },
      };

      setConversations((prev) =>
        prev.map((conv) =>
          conv.id === activeId
            ? {
                ...conv,
                messages: conv.messages.map(m => m.id === thinkingMessageId ? assistantMessage : m),
                updatedAt: assistantMessage.timestamp,
              }
            : conv,
        ),
      );

      // Phase 11C voice bridge: speak the assistant response when voice is enabled.
      // Own try/catch so a TTS/playback failure never disturbs the displayed text.
      if (voiceEnabled) {
        try {
          const voiceResponse = await voiceApi.synthesize(response.response);
          const audioData = voiceResponse.audio_output?.audio_data ?? null;
          const mimeType = voiceResponse.audio_output?.mime_type ?? '';

          if (audioData && mimeType) {
            setVoiceState('SPEAKING');
            await play(audioData, mimeType, () => setVoiceState('IDLE'));
          } else {
            setVoiceState('IDLE');
          }
        } catch (voiceError) {
          console.error('Voice synthesis/playback failed:', voiceError);
          setVoiceState('ERROR');
        }
      }
    } catch (err) {
      const errorText = err instanceof Error
        ? err.message
        : 'Failed to send message. Please try again.';
      const errorMessage: Message = {
        id: `msg-err-${Date.now()}`,
        role: 'assistant',
        content: '',
        timestamp: new Date().toISOString(),
        state: 'error',
        error: errorText,
      };

      setConversations((prev) =>
        prev.map((conv) =>
          conv.id === activeId
            ? {
                ...conv,
                messages: conv.messages.map(m => m.id === thinkingMessageId ? errorMessage : m),
                updatedAt: errorMessage.timestamp,
              }
            : conv,
        ),
      );

      setError(errorText);
    } finally {
      setIsProcessing(false);
    }
  };

  const handleQuickCommand = (command: string) => {
    handleSend(command);
  };

  const handleNewConversation = () => {
    const newConv: Conversation = {
      id: `conv-${Date.now()}`,
      title: 'New Conversation',
      messages: [],
      updatedAt: new Date().toISOString(),
    };
    setConversations((prev) => [newConv, ...prev]);
    setActiveId(newConv.id);
  };

  const handleRetry = () => {
    setError(null);
    // Retry last failed message if exists
    const lastMessage = activeConversation?.messages[activeConversation.messages.length - 1];
    if (lastMessage?.role === 'user') {
      handleSend(lastMessage.content);
    }
  };

  const getOrbState = (): OrbState => {
    if (error || voiceState === 'ERROR') return 'ERROR';
    if (voiceState === 'SPEAKING') return 'SPEAKING';
    if (isProcessing) {
      const lastMessage = activeConversation?.messages[activeConversation.messages.length - 1];
      if (lastMessage?.role === 'assistant' && lastMessage.content && lastMessage.content.length > 0) {
        return 'RESPONDING';
      }
      return 'THINKING';
    }
    return 'IDLE';
  };

  useEffect(() => {
    const state = getOrbState();
    const root = document.documentElement;

    const stateColors: Record<OrbState, { glow: string; ambient: string }> = {
      IDLE: { glow: 'rgba(0, 212, 255, 0.4)', ambient: 'rgba(0, 212, 255, 0.05)' },
      THINKING: { glow: 'rgba(0, 212, 255, 0.7)', ambient: 'rgba(0, 212, 255, 0.08)' },
      RESPONDING: { glow: 'rgba(0, 212, 255, 0.9)', ambient: 'rgba(0, 212, 255, 0.1)' },
      SPEAKING: { glow: 'rgba(0, 212, 255, 0.6)', ambient: 'rgba(0, 212, 255, 0.07)' },
      ERROR: { glow: 'rgba(239, 68, 68, 0.6)', ambient: 'rgba(239, 68, 68, 0.08)' },
    };

    const config = stateColors[state];
    root.style.setProperty('--sentinel-glow-color', config.glow);
    root.style.setProperty('--sentinel-ambient-color', config.ambient);
  }, [isProcessing, error, voiceState, activeConversation]);

  const handleWorkflowConfirm = async (
    workflowId: string,
    stepId: string,
    confirmationId: string
  ) => {
    // Phase 12E: never call the confirm endpoint without the server-issued
    // confirmation id (backend rejects gated confirms without it).
    if (!confirmationId) return;
    try {
      await workflowsApi.confirmStep(workflowId, {
        step_id: stepId,
        confirmation_id: confirmationId,
      });
      await workflowsApi.resume(workflowId);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Confirmation failed');
    }
  };

  const handleComputerConfirm = async (action: {
    action_type: string;
    parameters: Record<string, unknown>;
  }) => {
    setComputerPermissionDenied(null);
    try {
      const data = await computerApi.executeAction(action, true);

      if (data.requires_confirmation && data.confirmation_id) {
        // Gated action: the server minted a pending confirmation. Surface it
        // to the HUD; execution happens via confirmAction only.
        setPendingComputerConfirmation({
          confirmationId: data.confirmation_id,
          actionType: data.action_type,
        });
        return;
      }

      if (!data.success) {
        // Phase 12C/12D: permission denials arrive as HTTP 200 + success=false.
        // Keep them distinguishable from ordinary execution errors.
        const message = data.error ?? 'Action failed';
        if (message.toLowerCase().includes('permission')) {
          setComputerPermissionDenied(message);
        } else {
          setError(message);
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Action failed');
    }
  };

  const handleComputerConfirmPending = async (confirmationId: string) => {
    try {
      const data = await computerApi.confirmAction(confirmationId);
      setPendingComputerConfirmation(null);
      if (!data.success) {
        const message = data.error ?? 'Action failed';
        if (message.toLowerCase().includes('permission')) {
          setComputerPermissionDenied(message);
        } else {
          setError(message);
        }
      }
    } catch (err) {
      setPendingComputerConfirmation(null);
      setError(err instanceof Error ? err.message : 'Confirmation failed');
    }
  };

  const handleComputerDeny = async (confirmationId: string) => {
    try {
      await computerApi.denyAction(confirmationId);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Deny failed');
    } finally {
      setPendingComputerConfirmation(null);
    }
  };

  return (
    <div className="flex h-full relative overflow-hidden">
      {/* Ambient Background */}
      <div
        className={`fixed inset-0 pointer-events-none transition-colors duration-1000 ${
          prefersReducedMotion ? '' : 'animate-ambient-pulse'
        }`}
        style={{
          background: `radial-gradient(circle at 50% 40%, var(--sentinel-ambient-color) 0%, transparent 70%)`,
          zIndex: -1
        }}
      />
      <div
        className="fixed inset-0 pointer-events-none transition-colors duration-1000"
        style={{
          background: `radial-gradient(circle at 20% 80%, var(--sentinel-ambient-color) 0%, transparent 50%)`,
          opacity: 0.5,
          zIndex: -1
        }}
      />

      <aside className="flex w-64 shrink-0 flex-col border-r border-sentinel-600/30 bg-sentinel-900/30 z-10">
        <div className="flex items-center justify-between border-b border-sentinel-600/30 px-4 py-3">
          <span className="text-xs font-semibold uppercase tracking-wider text-sentinel-400">
            Conversations
          </span>
          <button onClick={handleNewConversation} className="btn-ghost p-1.5" title="New chat" aria-label="New conversation">
            <Plus className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto">
          {conversations.map((conv) => (
            <button
              key={conv.id}
              onClick={() => setActiveId(conv.id)}
              className={`w-full border-b border-sentinel-600/10 px-4 py-3 text-left transition-colors ${
                conv.id === activeId
                  ? 'bg-accent/5 border-l-2 border-l-accent'
                  : 'hover:bg-sentinel-800/30'
              }`}
              aria-label={`Conversation: ${conv.title}`}
            >
              <p className="truncate text-sm font-medium text-sentinel-100">{conv.title}</p>
              <p className="mt-0.5 text-[10px] text-sentinel-500">
                {conv.messages.length} messages
              </p>
            </button>
          ))}
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        {activeConversation ? (
          <>
            <div className="flex flex-col items-center justify-center py-8">
              <SentinelOrb
                state={getOrbState()}
                voiceEnabled={voiceEnabled}
              />
            </div>
            <SentinelHUD
              activeWorkflowId={activeWorkflowId}
              onWorkflowConfirm={handleWorkflowConfirm}
              onComputerConfirm={handleComputerConfirm}
              onComputerConfirmPending={handleComputerConfirmPending}
              onComputerDeny={handleComputerDeny}
              pendingComputerConfirmation={pendingComputerConfirmation}
              computerPermissionDenied={computerPermissionDenied}
              currentVisionObservation={visionObservation ?? undefined}
              currentVisionStatus={visionStatus}
              visionMetadata={visionMetadata ?? undefined}
              visionError={visionError ?? undefined}
            />
            {/* Status Bar */}
            <div className="flex items-center justify-between border-b border-sentinel-600/30 bg-sentinel-900/40 px-4 py-2">
              <div className="flex items-center gap-2">
                <span className="text-[9px] font-mono text-sentinel-600 mr-2">SYS_VER: 1.0.0</span>
                {backendStatus === 'online' && (
                  <>
                    <div className="h-1.5 w-1.5 rounded-full bg-accent-green animate-pulse" />
                    <span className="text-xs text-sentinel-400">Sentinel Online</span>
                  </>
                )}
                {backendStatus === 'offline' && (
                  <>
                    <div className="h-1.5 w-1.5 rounded-full bg-accent-red animate-pulse" />
                    <span className="text-xs text-sentinel-400">Sentinel Offline</span>
                  </>
                )}
                {backendStatus === 'checking' && (
                  <>
                    <Activity className="h-4 w-4 animate-spin text-sentinel-400" />
                    <span className="text-xs text-sentinel-400">Checking...</span>
                  </>
                )}
              </div>
              <div className="flex items-center gap-2">
                <span className="text-[9px] font-mono text-sentinel-600 mr-2">SEC_LVL: ALPHA</span>
                {isProcessing && (
                  <>
                    <Activity className="h-4 w-4 animate-spin text-accent" />
                    <span className="text-xs text-accent">Processing</span>
                  </>
                )}
                {!isProcessing && (
                  <>
                    <div className="h-1.5 w-1.5 rounded-full bg-sentinel-600 animate-pulse" />
                    <span className="text-xs text-sentinel-500">Idle</span>
                  </>
                )}
                {voiceState === 'SPEAKING' && (
                  <>
                    <div className="flex items-center gap-1 ml-2">
                      <div className="flex gap-0.5">
                        <div className="h-3 w-0.5 bg-accent animate-bounce" style={{ animationDuration: '0.6s' }} />
                        <div className="h-3 w-0.5 bg-accent animate-bounce" style={{ animationDuration: '0.8s' }} />
                        <div className="h-3 w-0.5 bg-accent animate-bounce" style={{ animationDuration: '0.4s' }} />
                      </div>
                      <span className="text-xs text-accent font-medium">Sentinel Speaking...</span>
                    </div>
                    <button
                      onClick={stop}
                      className="btn-ghost p-1 ml-2 hover:text-accent-red transition-colors"
                      title="Stop audio"
                      aria-label="Stop audio"
                    >
                      <Square className="h-3 w-3 fill-current" />
                    </button>
                  </>
                )}
                {voiceState === 'ERROR' && (
                  <span className="text-xs text-accent-red ml-2">Voice playback unavailable</span>
                )}
              </div>
            </div>

            {/* Chat Window */}
            <div className="flex-1 overflow-hidden">
              <ChatWindow messages={activeConversation.messages} />
              <div ref={chatEndRef} />
            </div>

            {/* Error State */}
            {error && (
              <div className="px-6 pb-2">
                <ErrorState message={error} onRetry={handleRetry} showRetry />
              </div>
            )}

            {/* Quick Commands */}
            {!isProcessing && activeConversation.messages.length === 0 && (
              <div className="px-6 pb-4">
                <div className="panel p-4">
                  <p className="mb-3 text-xs font-medium text-sentinel-300">Quick Commands</p>
                  <div className="flex flex-wrap gap-2">
                    {QUICK_COMMANDS.map((cmd) => (
                      <button
                        key={cmd}
                        onClick={() => handleQuickCommand(cmd)}
                        className="rounded-lg px-3 py-1.5 text-xs text-sentinel-300 transition-colors hover:bg-sentinel-700/50 hover:text-sentinel-100"
                        aria-label={`Send command: ${cmd}`}
                      >
                        {cmd}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            )}

            {/* Input Bar */}
            <InputBar
              onSend={handleSend}
              disabled={isProcessing || backendStatus === 'offline'}
              voiceEnabled={voiceEnabled}
              onToggleVoice={() => setVoiceEnabled(!voiceEnabled)}
            />
          </>
        ) : (
          <div className="flex flex-1 items-center justify-center text-sentinel-400">
            Select or create a conversation
          </div>
        )}
      </div>
    </div>
  );
}

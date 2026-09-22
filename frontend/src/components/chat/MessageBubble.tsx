import type { Message } from '@/types';
import { Bot, User, ChevronDown, ChevronUp, Wrench, Activity } from 'lucide-react';
import { useState } from 'react';

interface MessageBubbleProps {
  message: Message;
  style?: React.CSSProperties;
}

export function MessageBubble({ message, style }: MessageBubbleProps) {
  const isUser = message.role === 'user';
  const isSystem = message.role === 'system';
  const [showMetadata, setShowMetadata] = useState(false);

  if (isSystem) {
    return (
      <div className="animate-fade-in flex justify-center" style={style}>
        <span className="rounded-full bg-sentinel-700/50 px-3 py-1 text-xs text-sentinel-400">
          {message.content}
        </span>
      </div>
    );
  }

  const hasMetadata = message.metadata && (
    message.metadata.intent ||
    message.metadata.requires_tool ||
    message.metadata.tool_name ||
    message.metadata.status
  );

  return (
    <div
      className={`animate-slide-up flex gap-3 ${isUser ? 'flex-row-reverse' : 'flex-row'}`}
      style={style}
    >
      <div
        className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg transition-all duration-300 ${
          isUser ? 'bg-accent-purple/20 shadow-glow-purple' : 'bg-accent/10 shadow-glow-cyan'
        }`}
      >
        {isUser ? (
          <User className="h-4 w-4 text-accent-purple" />
        ) : (
          <Bot className="h-4 w-4 text-accent" />
        )}
      </div>

      <div className={`max-w-[75%] ${isUser ? 'items-end' : 'items-start'}`}>
        <div className="mb-1 flex items-center gap-2">
          <span className="text-xs font-medium text-sentinel-300">
            {isUser ? 'You' : 'Sentinel'}
          </span>
          <span className="font-mono text-[10px] text-sentinel-500 opacity-60">
            {formatTime(message.timestamp)}
          </span>
          {message.state === 'thinking' && (
            <span className="flex items-center gap-1 text-[10px] text-accent">
              <Activity className="h-3 w-3 animate-spin" />
              Thinking
            </span>
          )}
        </div>

        <div
          className={`rounded-xl px-4 py-3 text-sm leading-relaxed ${
            isUser
              ? 'bg-accent-purple/10 text-sentinel-100 border border-accent-purple/20'
              : 'panel border-sentinel-600/30 text-sentinel-200'
          } ${message.error ? 'border-accent-red/50' : ''}`}
        >
          {message.error ? (
            <div className="text-accent-red">
              <p className="font-medium">Error</p>
              <p className="mt-1 text-xs">{message.error}</p>
            </div>
          ) : (
            <MessageContent content={message.content} />
          )}
        </div>

        {hasMetadata && !isUser && (
          <div className="mt-2">
            <button
              onClick={() => setShowMetadata(!showMetadata)}
              className="flex items-center gap-1 text-[10px] font-mono text-sentinel-400 hover:text-sentinel-300 transition-colors"
              aria-label={showMetadata ? 'Hide metadata' : 'Show metadata'}
            >
              {showMetadata ? (
                <ChevronUp className="h-3 w-3" />
              ) : (
                <ChevronDown className="h-3 w-3" />
              )}
              {message.metadata?.requires_tool ? (
                <span className="flex items-center gap-1">
                  <Wrench className="h-3 w-3" />
                  TOOL_EXECUTED
                </span>
              ) : (
                'PROCESS_DETAILS'
              )}
            </button>

            {showMetadata && (
              <div className="mt-2 rounded-lg bg-sentinel-800/50 p-3 text-[10px] font-mono space-y-1 border border-sentinel-600/20">
                {message.metadata?.intent && (
                  <div className="flex justify-between gap-4">
                    <span className="text-sentinel-400">INTENT:</span>
                    <span className="text-sentinel-200">{message.metadata.intent}</span>
                  </div>
                )}
                {message.metadata?.requires_tool && (
                  <div className="flex justify-between gap-4">
                    <span className="text-sentinel-400">TOOL:</span>
                    <span className="text-sentinel-200">
                      {message.metadata.tool_name || 'None'}
                    </span>
                  </div>
                )}
                {message.metadata?.status && (
                  <div className="flex justify-between gap-4">
                    <span className="text-sentinel-400">STATUS:</span>
                    <span className="text-sentinel-200">{message.metadata.status}</span>
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

function MessageContent({ content }: { content: string }) {
  const lines = content.split('\n');

  return (
    <div className="space-y-1">
      {lines.map((line, i) => {
        if (line.startsWith('• ') || line.startsWith('- ')) {
          return (
            <div key={i} className="flex gap-2 pl-1">
              <span className="text-accent">•</span>
              <span className="text-sentinel-200">{line.slice(2)}</span>
            </div>
          );
        }
        if (line.startsWith('**') && line.endsWith('**')) {
          return (
            <p key={i} className="font-semibold text-sentinel-50">
              {line.slice(2, -2)}
            </p>
          );
        }
        if (line.trim() === '') return <br key={i} />;
        return <p className="text-sentinel-200">{line}</p>;
      })}
    </div>
  );
}

function formatTime(timestamp: string): string {
  return new Date(timestamp).toLocaleTimeString([], {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  });
}

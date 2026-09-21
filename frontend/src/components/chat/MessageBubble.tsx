import type { Message } from '@/types';
import { Bot, User } from 'lucide-react';

interface MessageBubbleProps {
  message: Message;
  style?: React.CSSProperties;
}

export function MessageBubble({ message, style }: MessageBubbleProps) {
  const isUser = message.role === 'user';
  const isSystem = message.role === 'system';

  if (isSystem) {
    return (
      <div className="animate-fade-in flex justify-center" style={style}>
        <span className="rounded-full bg-sentinel-700/50 px-3 py-1 text-xs text-sentinel-400">
          {message.content}
        </span>
      </div>
    );
  }

  return (
    <div
      className={`animate-slide-up flex gap-3 ${isUser ? 'flex-row-reverse' : 'flex-row'}`}
      style={style}
    >
      <div
        className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${
          isUser ? 'bg-accent-purple/20' : 'bg-accent/10'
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
          <span className="text-[10px] text-sentinel-500">
            {formatTime(message.timestamp)}
          </span>
        </div>
        <div
          className={`rounded-xl px-4 py-3 text-sm leading-relaxed ${
            isUser
              ? 'bg-accent-purple/10 text-sentinel-100'
              : 'panel border-sentinel-600/30 text-sentinel-200'
          }`}
        >
          <MessageContent content={message.content} />
        </div>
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
              <span>{line.slice(2)}</span>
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
        return <p key={i}>{line}</p>;
      })}
    </div>
  );
}

function formatTime(timestamp: string): string {
  return new Date(timestamp).toLocaleTimeString([], {
    hour: '2-digit',
    minute: '2-digit',
  });
}

import type { Message } from '@/types';
import { MessageBubble } from './MessageBubble';

interface ChatWindowProps {
  messages: Message[];
}

export function ChatWindow({ messages }: ChatWindowProps) {
  return (
    <div className="flex flex-1 flex-col gap-4 overflow-y-auto px-6 py-4">
      {messages.length === 0 ? (
        <EmptyState />
      ) : (
        messages.map((message, index) => (
          <MessageBubble
            key={message.id}
            message={message}
            style={{ animationDelay: `${index * 50}ms` }}
          />
        ))
      )}
    </div>
  );
}

function EmptyState() {
  return (
    <div className="flex flex-1 flex-col items-center justify-center gap-4 text-center">
      <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-accent/10 shadow-glow">
        <span className="text-2xl">✦</span>
      </div>
      <div>
        <h3 className="text-lg font-semibold text-sentinel-100">Start a Conversation</h3>
        <p className="mt-1 max-w-sm text-sm text-sentinel-400">
          Ask Sentinel anything. Your conversations are saved and context is preserved
          across sessions.
        </p>
      </div>
    </div>
  );
}

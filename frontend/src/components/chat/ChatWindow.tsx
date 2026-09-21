import type { Message } from '@/types';
import { MessageBubble } from './MessageBubble';
import { Terminal, Zap } from 'lucide-react';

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
    <div className="flex flex-1 flex-col items-center justify-center gap-6 text-center py-12">
      <div className="relative">
        <div className="flex h-20 w-20 items-center justify-center rounded-2xl bg-accent/10 shadow-glow">
          <Terminal className="h-10 w-10 text-accent" />
        </div>
        <div className="absolute -right-2 -top-2 flex h-6 w-6 items-center justify-center rounded-full bg-accent-purple/20">
          <Zap className="h-3 w-3 text-accent-purple" />
        </div>
      </div>
      <div>
        <h3 className="text-xl font-semibold text-sentinel-100">Command Sentinel</h3>
        <p className="mt-2 max-w-sm text-sm text-sentinel-400">
          Enter commands, ask questions, or give instructions. Sentinel processes requests through its intelligent orchestration system.
        </p>
      </div>
      <div className="flex flex-wrap justify-center gap-3 text-xs text-sentinel-500">
        <span className="px-3 py-1 rounded-full bg-sentinel-800/50">AI Processing</span>
        <span className="px-3 py-1 rounded-full bg-sentinel-800/50">Tool Execution</span>
        <span className="px-3 py-1 rounded-full bg-sentinel-800/50">Memory Integration</span>
      </div>
    </div>
  );
}

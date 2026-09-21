import { useState } from 'react';
import { Plus } from 'lucide-react';
import { ChatWindow } from '@/components/chat/ChatWindow';
import { InputBar } from '@/components/chat/InputBar';
import { MOCK_CONVERSATIONS } from '@/data/mock';
import type { Conversation, Message } from '@/types';

const MOCK_REPLY =
  "I understand your question. As a mock response, I'm confirming that SentinelOS is running correctly with all UI components functional. In production, this would connect to the AI inference engine.";

export function ChatPage() {
  const [conversations, setConversations] = useState(MOCK_CONVERSATIONS);
  const [activeId, setActiveId] = useState(conversations[0]?.id ?? '');
  const [isTyping, setIsTyping] = useState(false);

  const activeConversation = conversations.find((c) => c.id === activeId);

  const handleSend = (content: string) => {
    const userMessage: Message = {
      id: `msg-${Date.now()}`,
      role: 'user',
      content,
      timestamp: new Date().toISOString(),
    };

    setConversations((prev) =>
      prev.map((conv) =>
        conv.id === activeId
          ? { ...conv, messages: [...conv.messages, userMessage], updatedAt: userMessage.timestamp }
          : conv,
      ),
    );

    setIsTyping(true);
    setTimeout(() => {
      const assistantMessage: Message = {
        id: `msg-${Date.now() + 1}`,
        role: 'assistant',
        content: MOCK_REPLY,
        timestamp: new Date().toISOString(),
      };

      setConversations((prev) =>
        prev.map((conv) =>
          conv.id === activeId
            ? {
                ...conv,
                messages: [...conv.messages, assistantMessage],
                updatedAt: assistantMessage.timestamp,
              }
            : conv,
        ),
      );
      setIsTyping(false);
    }, 1200);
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

  return (
    <div className="flex h-full">
      <aside className="flex w-64 shrink-0 flex-col border-r border-sentinel-600/30 bg-sentinel-900/30">
        <div className="flex items-center justify-between border-b border-sentinel-600/30 px-4 py-3">
          <span className="text-xs font-semibold uppercase tracking-wider text-sentinel-400">
            Conversations
          </span>
          <button onClick={handleNewConversation} className="btn-ghost p-1.5" title="New chat">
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
            <ChatWindow messages={activeConversation.messages} />
            {isTyping && <TypingIndicator />}
            <InputBar onSend={handleSend} disabled={isTyping} />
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

function TypingIndicator() {
  return (
    <div className="flex items-center gap-2 px-6 pb-2">
      <div className="flex gap-1">
        {[0, 1, 2].map((i) => (
          <span
            key={i}
            className="h-1.5 w-1.5 animate-pulse rounded-full bg-accent"
            style={{ animationDelay: `${i * 200}ms` }}
          />
        ))}
      </div>
      <span className="text-xs text-sentinel-400">Sentinel is thinking...</span>
    </div>
  );
}

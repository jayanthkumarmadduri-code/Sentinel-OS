import { useState, type KeyboardEvent } from 'react';
import { Send, Paperclip, Mic } from 'lucide-react';

interface InputBarProps {
  onSend: (message: string) => void;
  disabled?: boolean;
  placeholder?: string;
}

export function InputBar({
  onSend,
  disabled = false,
  placeholder = 'Message Sentinel...',
}: InputBarProps) {
  const [value, setValue] = useState('');

  const handleSend = () => {
    const trimmed = value.trim();
    if (!trimmed || disabled) return;
    onSend(trimmed);
    setValue('');
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="border-t border-sentinel-600/30 bg-sentinel-900/40 px-6 py-4">
      <div className="panel flex items-end gap-2 rounded-xl p-2">
        <button
          className="btn-ghost shrink-0 p-2"
          title="Attach file"
          disabled={disabled}
        >
          <Paperclip className="h-4 w-4" />
        </button>

        <textarea
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          disabled={disabled}
          rows={1}
          className="max-h-32 min-h-[40px] flex-1 resize-none bg-transparent px-2 py-2 text-sm text-sentinel-100 placeholder-sentinel-400 outline-none"
        />

        <button className="btn-ghost shrink-0 p-2" title="Voice input" disabled={disabled}>
          <Mic className="h-4 w-4" />
        </button>

        <button
          onClick={handleSend}
          disabled={!value.trim() || disabled}
          className="btn-primary flex shrink-0 items-center gap-1.5 px-3 py-2 disabled:cursor-not-allowed disabled:opacity-40"
        >
          <Send className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Send</span>
        </button>
      </div>

      <p className="mt-2 text-center text-[10px] text-sentinel-500">
        Sentinel can make mistakes. Verify important information.
      </p>
    </div>
  );
}

import { useState, useRef, type KeyboardEvent, useEffect } from 'react';
import { Send, Paperclip, Mic, Terminal, Volume2, VolumeX } from 'lucide-react';

interface InputBarProps {
  onSend: (message: string) => void;
  disabled?: boolean;
  placeholder?: string;
  voiceEnabled: boolean;
  onToggleVoice: () => void;
}

export function InputBar({
  onSend,
  disabled = false,
  placeholder = 'Command Sentinel...',
  voiceEnabled,
  onToggleVoice,
}: InputBarProps) {
  const [value, setValue] = useState('');
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 128)}px`;
    }
  }, [value]);

  const handleSend = () => {
    const trimmed = value.trim();
    if (!trimmed || disabled) return;
    onSend(trimmed);
    setValue('');
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
    }
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="border-t border-sentinel-600/30 bg-sentinel-900/40 px-6 py-4 transition-colors duration-1000">
      <div className="panel flex items-end gap-2 rounded-xl p-2 transition-all duration-300 focus-within:ring-1 focus-within:ring-accent/30 focus-within:shadow-[0_0_15px_rgba(0,212,255,0.1)]">
        <button
          className="btn-ghost shrink-0 p-2 opacity-50 cursor-not-allowed"
          title="Attach file (coming soon)"
          disabled
          aria-label="Attach file"
        >
          <Paperclip className="h-4 w-4" />
        </button>

        <div className="relative flex-1">
          <Terminal className="absolute left-3 top-3 h-4 w-4 text-sentinel-500" />
          <textarea
            ref={textareaRef}
            value={value}
            onChange={(e) => setValue(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={placeholder}
            disabled={disabled}
            rows={1}
            className="min-h-[40px] max-h-32 w-full resize-none bg-transparent px-2 py-2 pl-10 text-sm text-sentinel-100 placeholder-sentinel-400 outline-none transition-all"
            aria-label="Command input"
          />
        </div>

        <button
          className="btn-ghost shrink-0 p-2 opacity-50 cursor-not-allowed"
          title="Voice input (coming soon)"
          disabled
          aria-label="Voice input"
        >
          <Mic className="h-4 w-4" />
        </button>

        <button
          onClick={onToggleVoice}
          className={`btn-ghost shrink-0 p-2 transition-colors ${
            voiceEnabled ? 'text-accent' : 'text-sentinel-500'
          }`}
          title="Toggle Voice Presence"
          aria-label="Toggle voice presence"
        >
          {voiceEnabled ? (
            <Volume2 className="h-4 w-4" />
          ) : (
            <VolumeX className="h-4 w-4" />
          )}
        </button>

        <button
          onClick={handleSend}
          disabled={!value.trim() || disabled}
          className="btn-primary flex shrink-0 items-center gap-1.5 px-3 py-2 disabled:cursor-not-allowed disabled:opacity-40 transition-transform active:scale-95"
          aria-label="Send command"
        >
          <Send className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Send</span>
        </button>
      </div>

      <div className="mt-2 flex items-center justify-between">
        <p className="text-[10px] text-sentinel-500">
          <span className="hidden sm:inline">Press Enter to send, Shift+Enter for newline</span>
          <span className="sm:hidden">Tap to send</span>
        </p>
        <p className="text-[10px] text-sentinel-500">
          Sentinel can make mistakes. Verify important information.
        </p>
      </div>
    </div>
  );
}

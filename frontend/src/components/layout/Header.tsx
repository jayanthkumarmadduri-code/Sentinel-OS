import { useLocation } from 'react-router-dom';
import { Minus, Square, X, Search, Bell, LogOut } from 'lucide-react';
import { useAuth } from '@/contexts/AuthContext';

const PAGE_TITLES: Record<string, string> = {
  '/': 'Dashboard',
  '/chat': 'Chat',
  '/memory': 'Memory',
  '/settings': 'Settings',
};

export function Header() {
  const { pathname } = useLocation();
  const { logout, currentUser } = useAuth();
  const title = PAGE_TITLES[pathname] ?? 'SentinelOS';

  const handleLogout = () => {
    logout();
  };

  return (
    <header className="drag-region flex h-14 shrink-0 items-center justify-between border-b border-sentinel-600/30 bg-sentinel-900/40 px-6">
      <div className="flex items-center gap-4">
        <h2 className="text-base font-semibold text-sentinel-50">{title}</h2>
        <div className="hidden h-4 w-px bg-sentinel-600/50 sm:block" />
        <div className="relative hidden sm:block">
          <Search className="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-sentinel-400" />
          <input
            type="text"
            placeholder="Search..."
            className="input-field w-56 py-1.5 pl-9 text-xs"
          />
        </div>
      </div>

      <div className="flex items-center gap-2">
        <button className="btn-ghost relative no-drag">
          <Bell className="h-4 w-4" />
          <span className="absolute right-1.5 top-1.5 h-1.5 w-1.5 rounded-full bg-accent-amber" />
        </button>

        <button
          onClick={handleLogout}
          className="btn-ghost no-drag"
          title="Logout"
        >
          <LogOut className="h-4 w-4" />
        </button>

        <div className="no-drag ml-2 flex items-center gap-1">
          <WindowButton icon={Minus} onClick={() => window.electronAPI?.minimize()} />
          <WindowButton icon={Square} onClick={() => window.electronAPI?.maximize()} />
          <WindowButton
            icon={X}
            onClick={() => window.electronAPI?.close()}
            className="hover:bg-accent-red/20 hover:text-accent-red"
          />
        </div>
      </div>
    </header>
  );
}

function WindowButton({
  icon: Icon,
  onClick,
  className = '',
}: {
  icon: React.ComponentType<{ className?: string }>;
  onClick: () => void;
  className?: string;
}) {
  return (
    <button
      onClick={onClick}
      className={`flex h-8 w-8 items-center justify-center rounded-md text-sentinel-400 transition-colors hover:bg-sentinel-700/50 hover:text-sentinel-100 ${className}`}
    >
      <Icon className="h-3.5 w-3.5" />
    </button>
  );
}

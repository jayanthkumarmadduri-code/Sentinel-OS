import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  MessageSquare,
  Brain,
  Settings,
  Shield,
  Terminal,
} from 'lucide-react';

const NAV_ITEMS = [
  { path: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { path: '/chat', label: 'Command', icon: Terminal, end: false },
  { path: '/memory', label: 'Memory', icon: Brain, end: false },
  { path: '/settings', label: 'Settings', icon: Settings, end: false },
];

export function Sidebar() {
  return (
    <aside className="flex w-[220px] shrink-0 flex-col border-r border-sentinel-600/30 bg-sentinel-900/60">
      <div className="flex h-14 items-center gap-2.5 border-b border-sentinel-600/30 px-5">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent/10">
          <Shield className="h-4 w-4 text-accent" />
        </div>
        <div>
          <h1 className="text-sm font-semibold tracking-wide text-sentinel-50">
            Sentinel<span className="text-accent">OS</span>
          </h1>
          <p className="text-[10px] font-medium uppercase tracking-widest text-sentinel-400">
            v1.0.0
          </p>
        </div>
      </div>

      <nav className="flex-1 space-y-1 p-3">
        {NAV_ITEMS.map(({ path, label, icon: Icon, end }) => (
          <NavLink
            key={path}
            to={path}
            end={end}
            className={({ isActive }) =>
              `group flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-all duration-200 ${
                isActive
                  ? 'bg-accent/10 text-accent shadow-glow'
                  : 'text-sentinel-300 hover:bg-sentinel-700/40 hover:text-sentinel-100'
              }`
            }
          >
            <Icon className="h-4 w-4 shrink-0" />
            {label}
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-sentinel-600/30 p-4">
        <div className="panel rounded-lg p-3">
          <div className="flex items-center gap-2">
            <div className="h-2 w-2 animate-pulse-slow rounded-full bg-accent-green" />
            <span className="text-xs font-medium text-sentinel-200">System Online</span>
          </div>
          <p className="mt-1 text-[10px] text-sentinel-400">Sentinel Pro v2</p>
        </div>
      </div>
    </aside>
  );
}

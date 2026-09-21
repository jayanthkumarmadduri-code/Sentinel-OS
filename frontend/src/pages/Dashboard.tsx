import {
  Activity,
  ArrowUpRight,
  ArrowDownRight,
  Minus,
  MessageSquare,
  Brain,
  AlertTriangle,
  Zap,
  CheckCircle,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { useAuth } from '@/contexts/AuthContext';
import { MOCK_METRICS, MOCK_ACTIVITIES } from '@/data/mock';
import type { ActivityItem, SystemMetric } from '@/types';

export function DashboardPage() {
  const { currentUser } = useAuth();

  return (
    <div className="animate-fade-in space-y-6 p-6">
      <section>
        <h3 className="mb-1 text-lg font-semibold text-sentinel-50">
          Welcome back, {currentUser?.username || 'User'}
        </h3>
        <p className="text-sm text-sentinel-400">
          Here&apos;s an overview of your SentinelOS environment.
        </p>
      </section>

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {MOCK_METRICS.map((metric) => (
          <MetricCard key={metric.id} metric={metric} />
        ))}
      </section>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <section className="panel lg:col-span-2">
          <div className="flex items-center justify-between border-b border-sentinel-600/30 px-5 py-4">
            <h4 className="text-sm font-semibold text-sentinel-100">Recent Activity</h4>
            <Link to="/chat" className="text-xs text-accent hover:underline">
              View all
            </Link>
          </div>
          <div className="divide-y divide-sentinel-600/20">
            {MOCK_ACTIVITIES.map((activity) => (
              <ActivityRow key={activity.id} activity={activity} />
            ))}
          </div>
        </section>

        <section className="panel">
          <div className="border-b border-sentinel-600/30 px-5 py-4">
            <h4 className="text-sm font-semibold text-sentinel-100">Quick Actions</h4>
          </div>
          <div className="space-y-2 p-4">
            <QuickAction
              to="/chat"
              icon={MessageSquare}
              label="New Conversation"
              description="Start chatting with Sentinel"
            />
            <QuickAction
              to="/memory"
              icon={Brain}
              label="Browse Memory"
              description="View stored context and facts"
            />
            <QuickAction
              to="/settings"
              icon={Zap}
              label="Configure Model"
              description="Adjust AI parameters"
            />
          </div>
        </section>
      </div>

      <section className="panel">
        <div className="border-b border-sentinel-600/30 px-5 py-4">
          <h4 className="text-sm font-semibold text-sentinel-100">System Status</h4>
        </div>
        <div className="flex items-center gap-3 px-5 py-4">
          <CheckCircle className="h-5 w-5 text-accent-green" />
          <div>
            <p className="text-sm font-medium text-sentinel-100">Backend Online</p>
            <p className="text-xs text-sentinel-400">Connected to http://127.0.0.1:8000</p>
          </div>
        </div>
      </section>
    </div>
  );
}

function MetricCard({ metric }: { metric: SystemMetric }) {
  const statusColors = {
    healthy: 'text-accent-green',
    warning: 'text-accent-amber',
    critical: 'text-accent-red',
  };

  const trendIcons = {
    up: ArrowUpRight,
    down: ArrowDownRight,
    stable: Minus,
  };

  const TrendIcon = metric.trend ? trendIcons[metric.trend] : null;

  return (
    <div className="panel-hover p-5">
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium uppercase tracking-wider text-sentinel-400">
          {metric.label}
        </span>
        <span className={`h-2 w-2 rounded-full ${statusColors[metric.status]} bg-current`} />
      </div>
      <div className="mt-3 flex items-end gap-2">
        <span className="text-2xl font-bold text-sentinel-50">{metric.value}</span>
        {metric.unit && (
          <span className="mb-0.5 text-sm text-sentinel-400">{metric.unit}</span>
        )}
        {TrendIcon && (
          <TrendIcon className={`mb-1 h-4 w-4 ${statusColors[metric.status]}`} />
        )}
      </div>
    </div>
  );
}

function ActivityRow({ activity }: { activity: ActivityItem }) {
  const icons = {
    chat: MessageSquare,
    memory: Brain,
    system: Activity,
    alert: AlertTriangle,
  };

  const colors = {
    chat: 'text-accent',
    memory: 'text-accent-purple',
    system: 'text-accent-green',
    alert: 'text-accent-amber',
  };

  const Icon = icons[activity.type];

  return (
    <div className="flex items-start gap-3 px-5 py-3.5 transition-colors hover:bg-sentinel-800/30">
      <div className={`mt-0.5 ${colors[activity.type]}`}>
        <Icon className="h-4 w-4" />
      </div>
      <div className="min-w-0 flex-1">
        <p className="text-sm font-medium text-sentinel-100">{activity.title}</p>
        <p className="truncate text-xs text-sentinel-400">{activity.description}</p>
      </div>
      <span className="shrink-0 text-[10px] text-sentinel-500">
        {formatRelativeTime(activity.timestamp)}
      </span>
    </div>
  );
}

function QuickAction({
  to,
  icon: Icon,
  label,
  description,
}: {
  to: string;
  icon: React.ComponentType<{ className?: string }>;
  label: string;
  description: string;
}) {
  return (
    <Link
      to={to}
      className="flex items-center gap-3 rounded-lg p-3 transition-colors hover:bg-sentinel-700/30"
    >
      <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-accent/10">
        <Icon className="h-4 w-4 text-accent" />
      </div>
      <div>
        <p className="text-sm font-medium text-sentinel-100">{label}</p>
        <p className="text-xs text-sentinel-400">{description}</p>
      </div>
    </Link>
  );
}

function formatRelativeTime(timestamp: string): string {
  const diff = Date.now() - new Date(timestamp).getTime();
  const minutes = Math.floor(diff / 60000);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  return `${days}d ago`;
}

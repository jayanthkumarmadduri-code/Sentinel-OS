import { Activity, Cpu, HardDrive, Wifi } from 'lucide-react';
import { MOCK_SYSTEM_STATUS } from '@/data/mock';

export function StatusBar() {
  const { online, model, latency, memoryUsage, uptime } = MOCK_SYSTEM_STATUS;

  return (
    <footer className="flex h-7 shrink-0 items-center justify-between border-t border-sentinel-600/30 bg-sentinel-900/80 px-4 text-[11px]">
      <div className="flex items-center gap-4">
        <StatusItem
          icon={Wifi}
          label={online ? 'Connected' : 'Offline'}
          color={online ? 'text-accent-green' : 'text-accent-red'}
        />
        <StatusItem icon={Activity} label={model} />
        <StatusItem icon={Cpu} label={`${latency}ms`} />
        <StatusItem icon={HardDrive} label={`${memoryUsage}%`} />
      </div>

      <div className="flex items-center gap-4 text-sentinel-400">
        <span>Uptime: {uptime}</span>
        <span className="hidden sm:inline">SentinelOS &copy; 2026</span>
      </div>
    </footer>
  );
}

function StatusItem({
  icon: Icon,
  label,
  color = 'text-sentinel-400',
}: {
  icon: React.ComponentType<{ className?: string }>;
  label: string;
  color?: string;
}) {
  return (
    <div className={`flex items-center gap-1.5 ${color}`}>
      <Icon className="h-3 w-3" />
      <span>{label}</span>
    </div>
  );
}

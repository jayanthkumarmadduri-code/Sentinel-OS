import { useState } from 'react';
import { Search, Plus, Tag, Trash2, Star } from 'lucide-react';
import { MOCK_MEMORIES } from '@/data/mock';
import type { MemoryEntry } from '@/types';

const CATEGORY_STYLES: Record<
  MemoryEntry['category'],
  { label: string; color: string }
> = {
  preference: { label: 'Preference', color: 'bg-accent-purple/20 text-accent-purple' },
  fact: { label: 'Fact', color: 'bg-accent/20 text-accent' },
  context: { label: 'Context', color: 'bg-accent-green/20 text-accent-green' },
  instruction: { label: 'Instruction', color: 'bg-accent-amber/20 text-accent-amber' },
};

const IMPORTANCE_COLORS: Record<MemoryEntry['importance'], string> = {
  low: 'text-sentinel-400',
  medium: 'text-accent-amber',
  high: 'text-accent-red',
};

export function MemoryPage() {
  const [memories, setMemories] = useState(MOCK_MEMORIES);
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState<MemoryEntry['category'] | 'all'>('all');

  const filtered = memories.filter((mem) => {
    const matchesSearch =
      mem.title.toLowerCase().includes(search.toLowerCase()) ||
      mem.content.toLowerCase().includes(search.toLowerCase());
    const matchesFilter = filter === 'all' || mem.category === filter;
    return matchesSearch && matchesFilter;
  });

  const handleDelete = (id: string) => {
    setMemories((prev) => prev.filter((m) => m.id !== id));
  };

  return (
    <div className="animate-fade-in space-y-6 p-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h3 className="text-lg font-semibold text-sentinel-50">Memory Bank</h3>
          <p className="text-sm text-sentinel-400">
            Context and knowledge stored across sessions.
          </p>
        </div>
        <button className="btn-primary flex items-center gap-2 self-start">
          <Plus className="h-4 w-4" />
          Add Memory
        </button>
      </div>

      <div className="flex flex-col gap-3 sm:flex-row">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-sentinel-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search memories..."
            className="input-field pl-10"
          />
        </div>
        <div className="flex gap-2">
          {(['all', 'preference', 'fact', 'context', 'instruction'] as const).map((cat) => (
            <button
              key={cat}
              onClick={() => setFilter(cat)}
              className={`rounded-lg px-3 py-2 text-xs font-medium capitalize transition-colors ${
                filter === cat
                  ? 'bg-accent/10 text-accent'
                  : 'text-sentinel-400 hover:bg-sentinel-700/30 hover:text-sentinel-200'
              }`}
            >
              {cat}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {filtered.map((memory) => (
          <MemoryCard key={memory.id} memory={memory} onDelete={handleDelete} />
        ))}
      </div>

      {filtered.length === 0 && (
        <div className="panel flex flex-col items-center gap-3 py-16 text-center">
          <Tag className="h-8 w-8 text-sentinel-500" />
          <p className="text-sm text-sentinel-400">No memories found matching your criteria.</p>
        </div>
      )}
    </div>
  );
}

function MemoryCard({
  memory,
  onDelete,
}: {
  memory: MemoryEntry;
  onDelete: (id: string) => void;
}) {
  const category = CATEGORY_STYLES[memory.category];

  return (
    <div className="panel-hover group flex flex-col p-5">
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className={`rounded-md px-2 py-0.5 text-[10px] font-semibold uppercase ${category.color}`}>
            {category.label}
          </span>
          <Star className={`h-3 w-3 ${IMPORTANCE_COLORS[memory.importance]}`} />
        </div>
        <button
          onClick={() => onDelete(memory.id)}
          className="rounded-md p-1 text-sentinel-500 opacity-0 transition-all hover:bg-accent-red/10 hover:text-accent-red group-hover:opacity-100"
          title="Delete memory"
        >
          <Trash2 className="h-3.5 w-3.5" />
        </button>
      </div>

      <h4 className="mt-3 text-sm font-semibold text-sentinel-100">{memory.title}</h4>
      <p className="mt-1.5 flex-1 text-xs leading-relaxed text-sentinel-400">
        {memory.content}
      </p>

      <p className="mt-4 text-[10px] text-sentinel-500">
        Added {new Date(memory.createdAt).toLocaleDateString()}
      </p>
    </div>
  );
}

import { useState, useEffect } from 'react';
import { Search, Plus, Tag, Trash2 } from 'lucide-react';
import { Loading } from '@/components/ui/Loading';
import { Error } from '@/components/ui/Error';
import { memoryApi } from '@/api/memory';
import type { MemoryResponse } from '@/api/types';

function isError(error: unknown): error is Error {
  return error instanceof Error;
}

const CATEGORY_STYLES: Record<
  string,
  { label: string; color: string }
> = {
  preference: { label: 'Preference', color: 'bg-accent-purple/20 text-accent-purple' },
  fact: { label: 'Fact', color: 'bg-accent/20 text-accent' },
  context: { label: 'Context', color: 'bg-accent-green/20 text-accent-green' },
  instruction: { label: 'Instruction', color: 'bg-accent-amber/20 text-accent-amber' },
};

export function MemoryPage() {
  const [memories, setMemories] = useState<MemoryResponse[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState<string>('all');

  useEffect(() => {
    loadMemories();
  }, []);

  const loadMemories = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const response = await memoryApi.list({ limit: 100 });
      setMemories(response.memories);
    } catch (err) {
      const errorMessage = isError(err) ? err.message : 'Failed to load memories. Please try again.';
      setError(errorMessage);
    } finally {
      setIsLoading(false);
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await memoryApi.delete(id);
      setMemories((prev) => prev.filter((m) => m.id !== id));
    } catch (err) {
      const errorMessage = isError(err) ? err.message : 'Failed to delete memory. Please try again.';
      setError(errorMessage);
    }
  };

  const filtered = memories.filter((mem) => {
    const matchesSearch =
      mem.content.toLowerCase().includes(search.toLowerCase());
    const matchesFilter = filter === 'all' || mem.memory_type === filter;
    return matchesSearch && matchesFilter;
  });

  if (isLoading) {
    return <Loading message="Loading memories..." />;
  }

  if (error) {
    return <Error message={error} onRetry={loadMemories} showRetry />;
  }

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
  memory: MemoryResponse;
  onDelete: (id: number) => void;
}) {
  const category = CATEGORY_STYLES[memory.memory_type] || {
    label: memory.memory_type,
    color: 'bg-sentinel-700/30 text-sentinel-300',
  };

  return (
    <div className="panel-hover group flex flex-col p-5">
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className={`rounded-md px-2 py-0.5 text-[10px] font-semibold uppercase ${category.color}`}>
            {category.label}
          </span>
        </div>
        <button
          onClick={() => onDelete(memory.id)}
          className="rounded-md p-1 text-sentinel-500 opacity-0 transition-all hover:bg-accent-red/10 hover:text-accent-red group-hover:opacity-100"
          title="Delete memory"
        >
          <Trash2 className="h-3.5 w-3.5" />
        </button>
      </div>

      <p className="mt-3 flex-1 text-xs leading-relaxed text-sentinel-400">
        {memory.content}
      </p>

      <p className="mt-4 text-[10px] text-sentinel-500">
        Added {new Date(memory.created_at).toLocaleDateString()}
      </p>
    </div>
  );
}

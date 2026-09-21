import type {
  ActivityItem,
  Conversation,
  MemoryEntry,
  SystemMetric,
  SystemStatus,
  UserSettings,
} from '@/types';

export const MOCK_CONVERSATIONS: Conversation[] = [
  {
    id: 'conv-1',
    title: 'Project Architecture Review',
    updatedAt: '2026-07-16T10:30:00Z',
    messages: [
      {
        id: 'msg-1',
        role: 'user',
        content:
          'Can you review the proposed microservices architecture for our new platform?',
        timestamp: '2026-07-16T10:30:00Z',
      },
      {
        id: 'msg-2',
        role: 'assistant',
        content:
          "I've analyzed the architecture proposal. The service boundaries look well-defined, with clear separation between the API gateway, auth service, and data layer. I'd recommend adding a message queue between the event processor and notification service for better resilience.\n\nKey strengths:\n• Clean domain-driven design\n• Proper API versioning strategy\n• Good observability hooks\n\nAreas to improve:\n• Consider circuit breakers for external API calls\n• Add distributed tracing from day one",
        timestamp: '2026-07-16T10:30:15Z',
      },
      {
        id: 'msg-3',
        role: 'user',
        content: 'What message queue would you recommend?',
        timestamp: '2026-07-16T10:31:00Z',
      },
      {
        id: 'msg-4',
        role: 'assistant',
        content:
          'For your scale and requirements, I\'d recommend Apache Kafka for high-throughput event streaming, or RabbitMQ if you need simpler pub/sub patterns with lower operational overhead.\n\nGiven your team\'s existing AWS infrastructure, Amazon SQS with SNS would also be a pragmatic choice with minimal ops burden.',
        timestamp: '2026-07-16T10:31:20Z',
      },
    ],
  },
  {
    id: 'conv-2',
    title: 'Code Optimization Session',
    updatedAt: '2026-07-15T16:45:00Z',
    messages: [
      {
        id: 'msg-5',
        role: 'user',
        content: 'The dashboard is rendering slowly with large datasets. Help me optimize.',
        timestamp: '2026-07-15T16:45:00Z',
      },
      {
        id: 'msg-6',
        role: 'assistant',
        content:
          'I\'ve identified three bottlenecks in your rendering pipeline:\n\n1. **Unvirtualized lists** — Rendering 10k+ rows directly. Implement react-window.\n2. **Expensive re-renders** — Missing memoization on chart components.\n3. **N+1 API calls** — Fetching detail data per row instead of batching.\n\nStart with virtualization — it alone should give you a 10x improvement.',
        timestamp: '2026-07-15T16:45:30Z',
      },
    ],
  },
];

export const MOCK_MEMORIES: MemoryEntry[] = [
  {
    id: 'mem-1',
    title: 'Preferred Code Style',
    content: 'Uses TypeScript strict mode, prefers functional components with hooks.',
    category: 'preference',
    createdAt: '2026-07-10T08:00:00Z',
    importance: 'medium',
  },
  {
    id: 'mem-2',
    title: 'Tech Stack',
    content: 'Primary stack: React, Node.js, PostgreSQL, AWS. Evaluating Rust for performance-critical services.',
    category: 'fact',
    createdAt: '2026-07-08T14:30:00Z',
    importance: 'high',
  },
  {
    id: 'mem-3',
    title: 'Current Project',
    content: 'Building SentinelOS — an AI desktop application with Electron and React.',
    category: 'context',
    createdAt: '2026-07-16T09:00:00Z',
    importance: 'high',
  },
  {
    id: 'mem-4',
    title: 'Response Format',
    content: 'Prefers concise technical responses with code examples when relevant.',
    category: 'instruction',
    createdAt: '2026-07-05T11:00:00Z',
    importance: 'medium',
  },
  {
    id: 'mem-5',
    title: 'Meeting Schedule',
    content: 'Weekly architecture reviews on Thursdays at 2 PM.',
    category: 'fact',
    createdAt: '2026-07-01T10:00:00Z',
    importance: 'low',
  },
  {
    id: 'mem-6',
    title: 'Security Requirements',
    content: 'All API endpoints must use OAuth 2.0. No plaintext secrets in repositories.',
    category: 'instruction',
    createdAt: '2026-06-28T16:00:00Z',
    importance: 'high',
  },
];

export const MOCK_METRICS: SystemMetric[] = [
  {
    id: 'metric-1',
    label: 'Active Sessions',
    value: '12',
    trend: 'up',
    status: 'healthy',
  },
  {
    id: 'metric-2',
    label: 'Response Time',
    value: '142',
    unit: 'ms',
    trend: 'stable',
    status: 'healthy',
  },
  {
    id: 'metric-3',
    label: 'Memory Usage',
    value: '2.4',
    unit: 'GB',
    trend: 'up',
    status: 'warning',
  },
  {
    id: 'metric-4',
    label: 'Token Throughput',
    value: '1.2k',
    unit: '/min',
    trend: 'up',
    status: 'healthy',
  },
];

export const MOCK_ACTIVITIES: ActivityItem[] = [
  {
    id: 'act-1',
    type: 'chat',
    title: 'Architecture Review Completed',
    description: 'Analyzed microservices proposal with 4 recommendations.',
    timestamp: '2026-07-16T10:31:20Z',
  },
  {
    id: 'act-2',
    type: 'memory',
    title: 'Memory Updated',
    description: 'Added context: Building SentinelOS desktop application.',
    timestamp: '2026-07-16T09:00:00Z',
  },
  {
    id: 'act-3',
    type: 'system',
    title: 'Model Switched',
    description: 'Changed active model to Sentinel Pro v2.',
    timestamp: '2026-07-15T18:30:00Z',
  },
  {
    id: 'act-4',
    type: 'alert',
    title: 'High Memory Usage',
    description: 'Memory usage exceeded 80% threshold briefly.',
    timestamp: '2026-07-15T14:22:00Z',
  },
  {
    id: 'act-5',
    type: 'chat',
    title: 'Optimization Session',
    description: 'Identified 3 performance bottlenecks in dashboard.',
    timestamp: '2026-07-15T16:45:30Z',
  },
];

export const MOCK_SYSTEM_STATUS: SystemStatus = {
  online: true,
  model: 'Sentinel Pro v2',
  latency: 142,
  memoryUsage: 68,
  uptime: '4d 12h 34m',
};

export const DEFAULT_SETTINGS: UserSettings = {
  theme: 'dark',
  language: 'en',
  notifications: true,
  autoSave: true,
  model: 'sentinel-pro-v2',
  temperature: 0.7,
  maxTokens: 4096,
};

export const MODEL_OPTIONS = [
  { id: 'sentinel-pro-v2', name: 'Sentinel Pro v2', description: 'Most capable model' },
  { id: 'sentinel-fast', name: 'Sentinel Fast', description: 'Optimized for speed' },
  { id: 'sentinel-code', name: 'Sentinel Code', description: 'Specialized for coding' },
];

export const LANGUAGE_OPTIONS = [
  { id: 'en', name: 'English' },
  { id: 'es', name: 'Spanish' },
  { id: 'fr', name: 'French' },
  { id: 'de', name: 'German' },
  { id: 'ja', name: 'Japanese' },
];

export type MessageRole = 'user' | 'assistant' | 'system';

export interface Message {
  id: string;
  role: MessageRole;
  content: string;
  timestamp: string;
}

export interface Conversation {
  id: string;
  title: string;
  messages: Message[];
  updatedAt: string;
}

export interface MemoryEntry {
  id: string;
  title: string;
  content: string;
  category: 'preference' | 'fact' | 'context' | 'instruction';
  createdAt: string;
  importance: 'low' | 'medium' | 'high';
}

export interface SystemMetric {
  id: string;
  label: string;
  value: string;
  unit?: string;
  trend?: 'up' | 'down' | 'stable';
  status: 'healthy' | 'warning' | 'critical';
}

export interface ActivityItem {
  id: string;
  type: 'chat' | 'memory' | 'system' | 'alert';
  title: string;
  description: string;
  timestamp: string;
}

export interface NavItem {
  id: string;
  label: string;
  path: string;
  icon: string;
}

export interface UserSettings {
  theme: 'dark' | 'light';
  language: string;
  notifications: boolean;
  autoSave: boolean;
  model: string;
  temperature: number;
  maxTokens: number;
}

export interface SystemStatus {
  online: boolean;
  model: string;
  latency: number;
  memoryUsage: number;
  uptime: string;
}

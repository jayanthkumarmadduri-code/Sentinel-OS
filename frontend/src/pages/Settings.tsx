import { useState } from 'react';
import { Save, RotateCcw, Info } from 'lucide-react';
import {
  DEFAULT_SETTINGS,
  MODEL_OPTIONS,
  LANGUAGE_OPTIONS,
} from '@/data/mock';
import type { UserSettings } from '@/types';

export function SettingsPage() {
  const [settings, setSettings] = useState<UserSettings>(DEFAULT_SETTINGS);
  const [saved, setSaved] = useState(false);

  const update = <K extends keyof UserSettings>(key: K, value: UserSettings[K]) => {
    setSettings((prev) => ({ ...prev, [key]: value }));
    setSaved(false);
  };

  const handleSave = () => {
    setSaved(true);
    setTimeout(() => setSaved(false), 2000);
  };

  const handleReset = () => {
    setSettings(DEFAULT_SETTINGS);
    setSaved(false);
  };

  return (
    <div className="animate-fade-in mx-auto max-w-3xl space-y-8 p-6">
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-lg font-semibold text-sentinel-50">Settings</h3>
          <p className="text-sm text-sentinel-400">Configure your SentinelOS experience.</p>
        </div>
        <div className="flex gap-2">
          <button onClick={handleReset} className="btn-ghost flex items-center gap-1.5">
            <RotateCcw className="h-3.5 w-3.5" />
            Reset
          </button>
          <button onClick={handleSave} className="btn-primary flex items-center gap-1.5">
            <Save className="h-3.5 w-3.5" />
            {saved ? 'Saved!' : 'Save'}
          </button>
        </div>
      </div>

      <SettingsSection title="General">
        <SettingRow label="Language" description="Interface language (UI-only)">
          <select
            value={settings.language}
            onChange={(e) => update('language', e.target.value)}
            className="input-field w-48"
          >
            {LANGUAGE_OPTIONS.map((lang) => (
              <option key={lang.id} value={lang.id}>
                {lang.name}
              </option>
            ))}
          </select>
        </SettingRow>

        <SettingRow label="Notifications" description="Enable desktop notifications (UI-only)">
          <Toggle
            checked={settings.notifications}
            onChange={(v) => update('notifications', v)}
          />
        </SettingRow>

        <SettingRow label="Auto-save" description="Automatically save conversations (UI-only)">
          <Toggle checked={settings.autoSave} onChange={(v) => update('autoSave', v)} />
        </SettingRow>
      </SettingsSection>

      <SettingsSection title="AI Model">
        <SettingRow
          label="Active Model"
          description="Backend configured model (read-only)"
        >
          <div className="flex items-center gap-2">
            <select
              value={settings.model}
              onChange={(e) => update('model', e.target.value)}
              className="input-field w-64 opacity-50"
              disabled
            >
              {MODEL_OPTIONS.map((model) => (
                <option key={model.id} value={model.id}>
                  {model.name} — {model.description}
                </option>
              ))}
            </select>
            <span title="Configured in backend .env file">
              <Info className="h-4 w-4 text-sentinel-500" aria-label="Configured in backend .env file" />
            </span>
          </div>
        </SettingRow>

        <SettingRow
          label="Temperature"
          description={`Creativity level: ${settings.temperature} (UI-only)`}
        >
          <input
            type="range"
            min="0"
            max="1"
            step="0.1"
            value={settings.temperature}
            onChange={(e) => update('temperature', parseFloat(e.target.value))}
            className="w-48 accent-accent"
          />
        </SettingRow>

        <SettingRow label="Max Tokens" description="Maximum response length (UI-only)">
          <select
            value={settings.maxTokens}
            onChange={(e) => update('maxTokens', parseInt(e.target.value))}
            className="input-field w-48"
          >
            <option value={2048}>2,048</option>
            <option value={4096}>4,096</option>
            <option value={8192}>8,192</option>
            <option value={16384}>16,384</option>
          </select>
        </SettingRow>
      </SettingsSection>

      <SettingsSection title="Appearance">
        <SettingRow label="Theme" description="Application color theme (UI-only)">
          <div className="flex gap-2">
            {(['dark', 'light'] as const).map((theme) => (
              <button
                key={theme}
                onClick={() => update('theme', theme)}
                className={`rounded-lg px-4 py-2 text-xs font-medium capitalize transition-colors ${
                  settings.theme === theme
                    ? 'bg-accent/10 text-accent ring-1 ring-accent/30'
                    : 'bg-sentinel-700/30 text-sentinel-400 hover:text-sentinel-200'
                }`}
              >
                {theme}
              </button>
            ))}
          </div>
        </SettingRow>
      </SettingsSection>

      <SettingsSection title="About">
        <div className="space-y-2 px-5 py-4 text-sm text-sentinel-400">
          <p>
            <span className="font-medium text-sentinel-200">SentinelOS</span> v1.0.0
          </p>
          <p>Professional AI Desktop Application</p>
          <p className="font-mono text-xs text-sentinel-500">
            Electron • React • TypeScript
          </p>
        </div>
      </SettingsSection>
    </div>
  );
}

function SettingsSection({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  return (
    <section className="panel overflow-hidden">
      <div className="border-b border-sentinel-600/30 px-5 py-3">
        <h4 className="text-sm font-semibold text-sentinel-100">{title}</h4>
      </div>
      <div className="divide-y divide-sentinel-600/20">{children}</div>
    </section>
  );
}

function SettingRow({
  label,
  description,
  children,
}: {
  label: string;
  description: string;
  children: React.ReactNode;
}) {
  return (
    <div className="flex items-center justify-between gap-4 px-5 py-4">
      <div>
        <p className="text-sm font-medium text-sentinel-100">{label}</p>
        <p className="text-xs text-sentinel-400">{description}</p>
      </div>
      {children}
    </div>
  );
}

function Toggle({
  checked,
  onChange,
}: {
  checked: boolean;
  onChange: (value: boolean) => void;
}) {
  return (
    <button
      role="switch"
      aria-checked={checked}
      onClick={() => onChange(!checked)}
      className={`relative h-6 w-11 rounded-full transition-colors ${
        checked ? 'bg-accent/30' : 'bg-sentinel-600'
      }`}
    >
      <span
        className={`absolute top-0.5 left-0.5 h-5 w-5 rounded-full transition-transform ${
          checked
            ? 'translate-x-5 bg-accent shadow-glow'
            : 'translate-x-0 bg-sentinel-300'
        }`}
      />
    </button>
  );
}

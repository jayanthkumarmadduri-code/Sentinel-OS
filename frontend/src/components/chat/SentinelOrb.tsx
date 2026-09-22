import React from 'react';

export type OrbState = 'IDLE' | 'THINKING' | 'RESPONDING' | 'SPEAKING' | 'ERROR';

interface SentinelOrbProps {
  state: OrbState;
  voiceEnabled: boolean;
  className?: string;
}

export function SentinelOrb({ state, voiceEnabled, className = '' }: SentinelOrbProps) {
  const prefersReducedMotion = typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  const stateConfigs = {
    IDLE: {
      color: 'var(--color-sentinel-400)',
      glow: 'rgba(59, 130, 246, 0.3)',
      animation: 'orb-breathe 4s ease-in-out infinite',
      label: 'Sentinel is idling',
    },
    THINKING: {
      color: 'var(--color-accent)',
      glow: 'rgba(59, 130, 246, 0.6)',
      animation: 'orb-rotate 2s linear infinite',
      label: 'Sentinel is thinking',
    },
    RESPONDING: {
      color: 'var(--color-accent)',
      glow: 'rgba(59, 130, 246, 0.8)',
      animation: 'orb-pulse 1.5s ease-in-out infinite',
      label: 'Sentinel is responding',
    },
    SPEAKING: {
      color: 'var(--color-accent)',
      glow: 'rgba(59, 130, 246, 0.7)',
      animation: 'orb-speak 0.5s ease-in-out infinite',
      label: 'Sentinel is speaking',
    },
    ERROR: {
      color: 'var(--color-accent-red)',
      glow: 'rgba(239, 68, 68, 0.4)',
      animation: 'orb-error 2s ease-in-out infinite',
      label: 'Sentinel encountered an error',
    },
  };

  const config = stateConfigs[state];

  return (
    <div
      className={`relative flex items-center justify-center ${className}`}
      aria-label={config.label}
      aria-live="polite"
    >
      <style>{`
        @keyframes orb-breathe {
          0%, 100% { transform: scale(1); opacity: 0.6; }
          50% { transform: scale(1.05); opacity: 0.9; }
        }
        @keyframes orb-rotate {
          from { transform: rotate(0deg); }
          to { transform: rotate(360deg); }
        }
        @keyframes orb-pulse {
          0%, 100% { transform: scale(1); filter: brightness(1); }
          50% { transform: scale(1.1); filter: brightness(1.3); }
        }
        @keyframes orb-speak {
          0%, 100% { transform: scale(1); }
          50% { transform: scale(1.15); }
        }
        @keyframes orb-error {
          0%, 100% { opacity: 0.7; }
          50% { opacity: 0.4; }
        }
        .reduced-motion * {
          animation: none !important;
          transition: none !important;
        }
      `}</style>

      <div
        className={`relative w-24 h-24 rounded-full transition-all duration-700 ${prefersReducedMotion ? 'reduced-motion' : ''}`}
        style={{
          boxShadow: `0 0 40px 10px ${config.glow}`,
          backgroundColor: config.color,
        }}
      >
        {/* Inner Core */}
        <div
          className="absolute inset-2 rounded-full bg-white/20 blur-sm"
          style={{
            animation: state !== 'IDLE' ? config.animation : 'none',
            willChange: 'transform, opacity'
          }}
        />

        {/* Energy Rings */}
        <svg className="absolute inset-0 w-full h-full overflow-visible" viewBox="0 0 100 100">
          <circle
            cx="50" cy="50" r="45"
            fill="none"
            stroke="currentColor"
            strokeWidth="0.5"
            className="text-sentinel-500/30"
            style={{
              animation: state === 'THINKING' ? 'orb-rotate 4s linear infinite' : 'none',
              transformOrigin: 'center'
            }}
          />
          <circle
            cx="50" cy="50" r="55"
            fill="none"
            stroke="currentColor"
            strokeWidth="0.2"
            className="text-sentinel-500/20"
            style={{
              animation: state === 'THINKING' ? 'orb-rotate 8s linear infinite reverse' : 'none',
              transformOrigin: 'center'
            }}
          />
        </svg>

        {/* Center Point */}
        <div className="absolute inset-0 flex items-center justify-center">
          <div className="w-2 h-2 bg-white rounded-full shadow-[0_0_10px_rgba(255,255,255,0.8)]" />
        </div>
      </div>
    </div>
  );
}

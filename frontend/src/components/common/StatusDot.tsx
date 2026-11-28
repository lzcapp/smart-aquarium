interface StatusDotProps {
  state: 'OK' | 'DEGRADED' | 'UNAVAILABLE' | boolean;
  label?: string;
}

/** 在线 / 离线 / 降级状态点。 */
export default function StatusDot({ state, label }: StatusDotProps) {
  const normalized =
    typeof state === 'boolean' ? (state ? 'OK' : 'UNAVAILABLE') : state;
  const color =
    normalized === 'OK' ? 'var(--ok)' : normalized === 'DEGRADED' ? 'var(--warn)' : 'var(--danger)';
  const text = label ?? (normalized === 'OK' ? '在线' : normalized === 'DEGRADED' ? '降级' : '离线');

  return (
    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6, color: 'var(--text-2)', fontSize: 11 }}>
      <span
        aria-hidden
        style={{ width: 6, height: 6, borderRadius: '50%', background: color, flexShrink: 0 }}
      />
      {text}
    </span>
  );
}

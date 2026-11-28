import type { ReactNode } from 'react';

interface StatCardProps {
  label: string;
  value: string | number;
  unit?: string;
  hint?: string;
  accent?: boolean;
  color?: string;
  footer?: ReactNode;
}

/** 指标卡：衬线大数字 + 单位 + 来源/目标带标注。 */
export default function StatCard({
  label,
  value,
  unit = '',
  hint,
  accent = false,
  color,
  footer,
}: StatCardProps) {
  return (
    <div
      style={{
        background: 'var(--surface)',
        border: `1px solid ${accent ? 'rgba(200,164,92,.35)' : 'var(--line)'}`,
        borderRadius: 'var(--radius)',
        padding: '18px 20px',
        minWidth: 0,
      }}
    >
      <div style={{ fontSize: 11, color: 'var(--text-3)', letterSpacing: 1.5 }}>{label}</div>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 6, marginTop: 10 }}>
        <span
          className="tnum"
          style={{
            fontFamily: 'var(--serif)',
            fontSize: accent ? 42 : 28,
            lineHeight: 1.1,
            color: color ?? (accent ? 'var(--accent)' : 'var(--text)'),
          }}
        >
          {value}
        </span>
        {unit && <span style={{ fontSize: 12, color: 'var(--text-2)' }}>{unit}</span>}
      </div>
      {hint && <div style={{ marginTop: 8, fontSize: 11, color: 'var(--text-3)' }}>{hint}</div>}
      {footer}
    </div>
  );
}

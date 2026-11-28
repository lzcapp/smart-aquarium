import type { ReactNode } from 'react';

interface SectionHeadingProps {
  number: string;
  title: string;
  extra?: ReactNode;
}

/** `01 / 今日概览` 编号区块标题 + 细线。 */
export default function SectionHeading({ number, title, extra }: SectionHeadingProps) {
  return (
    <div style={{ marginBottom: 18 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 14, flexWrap: 'wrap' }}>
        <span className="tnum" style={{ fontSize: 11, color: 'var(--accent)', letterSpacing: 2 }}>
          {number}
        </span>
        <span style={{ color: 'var(--line)', width: 1, height: 14 }} />
        <h2 style={{ fontSize: 17, letterSpacing: 1 }}>{title}</h2>
        <div style={{ flex: 1 }} />
        {extra}
      </div>
      <div style={{ height: 1, background: 'var(--line)', marginTop: 12 }} />
    </div>
  );
}

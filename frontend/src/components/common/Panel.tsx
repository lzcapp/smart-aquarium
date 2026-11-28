import type { ReactNode, CSSProperties } from 'react';

interface PanelProps {
  children: ReactNode;
  title?: string;
  extra?: ReactNode;
  style?: CSSProperties;
  padded?: boolean;
}

/** 1px 细边框、5px 圆角的面板容器。 */
export default function Panel({ children, title, extra, style, padded = true }: PanelProps) {
  return (
    <section
      style={{
        background: 'var(--surface)',
        border: '1px solid var(--line)',
        borderRadius: 'var(--radius)',
        padding: padded ? 20 : 0,
        minWidth: 0,
        ...style,
      }}
    >
      {(title || extra) && (
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 10, marginBottom: 14 }}>
          {title && <h3 style={{ fontSize: 14, color: 'var(--text)' }}>{title}</h3>}
          {extra}
        </div>
      )}
      {children}
    </section>
  );
}

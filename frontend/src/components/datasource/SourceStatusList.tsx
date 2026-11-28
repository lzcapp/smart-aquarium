import type { SourceDescriptor, SourceKind } from '@/types/datasource';
import { SOURCE_KIND_LABEL } from '@/types/datasource';
import StatusDot from '@/components/common/StatusDot';

interface SourceStatusListProps {
  sources: SourceDescriptor[];
  activeSource: SourceKind | null;
}

/** 四种数据源状态列表。 */
export default function SourceStatusList({ sources, activeSource }: SourceStatusListProps) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      {(Object.keys(SOURCE_KIND_LABEL) as SourceKind[]).map((kind) => {
        const item = sources.find((source) => source.kind === kind);
        const active = activeSource === kind;
        return (
          <div
            key={kind}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 12,
              padding: '12px 14px',
              border: `1px solid ${active ? 'rgba(200,164,92,.35)' : 'var(--line)'}`,
              borderRadius: 'var(--radius)',
              background: active ? 'rgba(200,164,92,.05)' : 'var(--surface-2)',
              flexWrap: 'wrap',
            }}
          >
            <StatusDot state={item?.health ?? 'UNAVAILABLE'} />
            <div style={{ minWidth: 110, flex: 1 }}>
              <div style={{ fontSize: 13 }}>{SOURCE_KIND_LABEL[kind]}</div>
              <div style={{ fontSize: 10, color: 'var(--text-3)' }}>
                {item?.configured ? '已配置凭证' : '未配置凭证'}
                {active ? ' · 当前生效' : ''}
              </div>
            </div>
            <div style={{ fontSize: 11, color: 'var(--text-2)', maxWidth: 300, textAlign: 'right' }}>
              {item?.detail || '—'}
            </div>
          </div>
        );
      })}
    </div>
  );
}

/** 统一时间线列表：按日期分组、类型圆点、legacy 标签、倒序。 */
import { useApi } from '@/hooks/useApi';
import Loading from '@/components/common/Loading';
import EmptyState from '@/components/common/EmptyState';
import timelineApi from '@/api/timeline';
import { TIMELINE_DOT_COLOR, type TimelineItem } from '@/types/timeline';
import { dayjs } from '@/utils/date';

interface TimelineListProps {
  limit?: number;
  types?: string;
  refreshKey?: number;
}

/** 相对日期分组标签。 */
function groupLabel(value: string): string {
  const target = dayjs(value).startOf('day');
  const today = dayjs().startOf('day');
  const diff = today.diff(target, 'day');
  if (diff === 0) return '今天';
  if (diff === 1) return '昨天';
  return target.format('M月D日');
}

function groupItems(items: TimelineItem[]): Array<{ label: string; items: TimelineItem[] }> {
  const buckets: Array<{ label: string; items: TimelineItem[] }> = [];
  for (const item of items) {
    const label = groupLabel(item.occurredAt);
    const last = buckets[buckets.length - 1];
    if (last && last.label === label) {
      last.items.push(item);
    } else {
      buckets.push({ label, items: [item] });
    }
  }
  return buckets;
}

export default function TimelineList({ limit = 20, types, refreshKey = 0 }: TimelineListProps) {
  const timeline = useApi(() => timelineApi.list({ limit, types }), [limit, types, refreshKey]);
  const items = timeline.data?.items ?? [];

  if (timeline.loading) {
    return <Loading lines={4} />;
  }
  if (items.length === 0) {
    return <EmptyState text="暂无时间线记录" />;
  }

  return (
    <div>
      {groupItems(items).map((group) => (
        <div key={group.label} style={{ marginBottom: 16 }}>
          <div style={{ fontSize: 11, color: 'var(--text-3)', letterSpacing: 1, marginBottom: 10 }}>{group.label}</div>
          <div style={{ position: 'relative', paddingLeft: 18 }}>
            <div style={{ position: 'absolute', left: 3, top: 4, bottom: 4, width: 1, background: 'var(--line)' }} />
            {group.items.map((item) => (
              <div key={item.id} style={{ position: 'relative', paddingBottom: 14 }}>
                <span
                  style={{
                    position: 'absolute',
                    left: -18,
                    top: 4,
                    width: 8,
                    height: 8,
                    borderRadius: '50%',
                    background: TIMELINE_DOT_COLOR[item.type] ?? 'var(--accent)',
                  }}
                />
                <div style={{ display: 'flex', alignItems: 'baseline', gap: 8, flexWrap: 'wrap' }}>
                  <span style={{ fontSize: 13 }}>{item.title}</span>
                  <span
                    style={{
                      fontSize: 9,
                      padding: '1px 6px',
                      border: '1px solid var(--line)',
                      borderRadius: 'var(--radius)',
                      color: 'var(--text-3)',
                    }}
                  >
                    {item.typeLabel}
                  </span>
                  {item.legacy && (
                    <span style={{ fontSize: 9, padding: '1px 6px', borderRadius: 'var(--radius)', border: '1px solid rgba(200,164,92,.4)', color: 'var(--accent)' }}>
                      历史记录（未结构化）
                    </span>
                  )}
                </div>
                {item.summary && <div style={{ fontSize: 11, color: 'var(--text-3)', marginTop: 3 }}>{item.summary}</div>}
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

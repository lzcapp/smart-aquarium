/** 加鱼记录面板：列表 + 统计（累计加鱼数/平均体长）+ 新增入口。 */
import { useState } from 'react';
import { Button } from '@mui/material';
import AddIcon from '@mui/icons-material/Add';
import { useApi } from '@/hooks/useApi';
import { useMediaQuery } from '@/hooks/useMediaQuery';
import Loading from '@/components/common/Loading';
import EmptyState from '@/components/common/EmptyState';
import livestockEventsApi from '@/api/livestockEvents';
import { LIVESTOCK_EVENT_LABEL } from '@/types/livestockEvent';
import LivestockEventFormDrawer from './LivestockEventFormDrawer';

export default function LivestockEventPanel({ refreshKey = 0 }: { refreshKey: number }) {
  const { isMobile } = useMediaQuery();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [localKey, setLocalKey] = useState(0);
  const list = useApi(() => livestockEventsApi.list({ limit: 30 }), [refreshKey, localKey]);

  const items = list.data?.items ?? [];
  const stats = list.data?.stats ?? { totalAdded: 0, avgSizeCm: null };

  return (
    <div>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 14, flexWrap: 'wrap' }}>
        <div style={{ flex: 1, display: 'flex', gap: 20, flexWrap: 'wrap' }}>
          <span style={{ fontSize: 12, color: 'var(--text-2)' }}>累计加鱼 <b className="tnum" style={{ color: 'var(--accent)' }}>{stats.totalAdded}</b> 条</span>
          <span style={{ fontSize: 12, color: 'var(--text-2)' }}>平均体长 <b className="tnum" style={{ color: 'var(--accent)' }}>{stats.avgSizeCm ?? '—'}</b> cm</span>
        </div>
        <Button size="small" startIcon={<AddIcon />} onClick={() => setDrawerOpen(true)} sx={{ minHeight: 44, color: "var(--accent)" }}>
          加鱼记录
        </Button>
      </div>

      {list.loading ? (
        <Loading lines={4} />
      ) : items.length === 0 ? (
        <EmptyState text="暂无加鱼记录" />
      ) : isMobile ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          {items.map((item) => (
            <div key={item.id} style={{ border: '1px solid var(--line)', borderRadius: 'var(--radius)', padding: '12px 14px', background: 'var(--surface-2)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8 }}>
                <span style={{ fontSize: 14 }}>{item.speciesName}</span>
                <span className="tnum" style={{ color: 'var(--accent)', fontSize: 14 }}>×{item.count}</span>
              </div>
              <div style={{ fontSize: 11, color: 'var(--text-3)', marginTop: 4 }}>
                {LIVESTOCK_EVENT_LABEL[item.eventType]} · {item.eventDate}
                {item.sizeCm ? ` · ${item.sizeCm}cm` : ''}
                {item.unitPrice ? ` · ${item.unitPrice}元/尾` : ''}
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12, minWidth: 560 }}>
            <thead>
              <tr style={{ color: 'var(--text-3)', borderBottom: '1px solid var(--line)', textAlign: 'left' }}>
                {['日期', '品种', '类型', '数量', '体长', '单价'].map((h) => (
                  <th key={h} style={{ padding: '10px 12px', fontWeight: 400 }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr key={item.id} style={{ borderBottom: '1px solid var(--line)' }}>
                  <td className="tnum" style={{ padding: '10px 12px', color: 'var(--text-2)' }}>{item.eventDate}</td>
                  <td style={{ padding: '10px 12px' }}>{item.speciesName}</td>
                  <td style={{ padding: '10px 12px', color: 'var(--text-2)' }}>{LIVESTOCK_EVENT_LABEL[item.eventType]}</td>
                  <td className="tnum" style={{ padding: '10px 12px' }}>{item.count}</td>
                  <td className="tnum" style={{ padding: '10px 12px', color: 'var(--text-2)' }}>{item.sizeCm ?? '—'}</td>
                  <td className="tnum" style={{ padding: '10px 12px', color: 'var(--text-2)' }}>{item.unitPrice ?? '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <LivestockEventFormDrawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        onSaved={() => setLocalKey((v) => v + 1)}
      />
    </div>
  );
}

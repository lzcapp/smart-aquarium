/** 换水记录面板：列表 + 统计（总换水量/次数）+ 换水比例 + 新增入口。 */
import { useState } from 'react';
import { Button } from '@mui/material';
import AddIcon from '@mui/icons-material/Add';
import { useApi } from '@/hooks/useApi';
import { useMediaQuery } from '@/hooks/useMediaQuery';
import Loading from '@/components/common/Loading';
import EmptyState from '@/components/common/EmptyState';
import waterChangesApi from '@/api/waterChanges';
import { WATER_EVENT_LABEL, WATER_TYPE_LABEL } from '@/types/waterChange';
import { formatDateTime } from '@/utils/date';
import WaterChangeFormDrawer from './WaterChangeFormDrawer';

interface WaterChangePanelProps {
  tankVolumeL: number;
  refreshKey?: number;
}

export default function WaterChangePanel({ tankVolumeL, refreshKey = 0 }: WaterChangePanelProps) {
  const { isMobile } = useMediaQuery();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [localKey, setLocalKey] = useState(0);
  const list = useApi(() => waterChangesApi.list({ limit: 30 }), [refreshKey, localKey]);

  const items = list.data?.items ?? [];
  const stats = list.data?.stats ?? { totalVolumeL: 0, changeCount: 0 };

  return (
    <div>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 14, flexWrap: 'wrap' }}>
        <div style={{ flex: 1, display: 'flex', gap: 20, flexWrap: 'wrap' }}>
          <span style={{ fontSize: 12, color: 'var(--text-2)' }}>累计换水 <b className="tnum" style={{ color: 'var(--accent)' }}>{stats.totalVolumeL}</b> L</span>
          <span style={{ fontSize: 12, color: 'var(--text-2)' }}>换水次数 <b className="tnum" style={{ color: 'var(--accent)' }}>{stats.changeCount}</b> 次</span>
        </div>
        <Button size="small" startIcon={<AddIcon />} onClick={() => setDrawerOpen(true)} sx={{ minHeight: 44, color: "var(--accent)" }}>
          换水记录
        </Button>
      </div>

      {list.loading ? (
        <Loading lines={4} />
      ) : items.length === 0 ? (
        <EmptyState text="暂无换水记录" />
      ) : isMobile ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          {items.map((item) => (
            <div key={item.id} style={{ border: '1px solid var(--line)', borderRadius: 'var(--radius)', padding: '12px 14px', background: 'var(--surface-2)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8 }}>
                <span style={{ fontSize: 14 }}>{WATER_EVENT_LABEL[item.eventType]} {item.volumeL}L</span>
                <span className="tnum" style={{ color: 'var(--accent)', fontSize: 13 }}>{Math.round(item.changeRatio * 100)}%</span>
              </div>
              <div style={{ fontSize: 11, color: 'var(--text-3)', marginTop: 4 }}>
                {WATER_TYPE_LABEL[item.waterType]} · {formatDateTime(item.eventAt)}
                {item.warning ? ' · ⚠ 未除氯' : ''}
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12, minWidth: 560 }}>
            <thead>
              <tr style={{ color: 'var(--text-3)', borderBottom: '1px solid var(--line)', textAlign: 'left' }}>
                {['时间', '类型', '水量', '比例', '水源', '除氯'].map((h) => (
                  <th key={h} style={{ padding: '10px 12px', fontWeight: 400 }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr key={item.id} style={{ borderBottom: '1px solid var(--line)' }}>
                  <td className="tnum" style={{ padding: '10px 12px', color: 'var(--text-2)' }}>{formatDateTime(item.eventAt)}</td>
                  <td style={{ padding: '10px 12px' }}>{WATER_EVENT_LABEL[item.eventType]}</td>
                  <td className="tnum" style={{ padding: '10px 12px' }}>{item.volumeL}L</td>
                  <td className="tnum" style={{ padding: '10px 12px', color: item.changeRatio > 1 ? 'var(--warn)' : 'var(--text-2)' }}>{Math.round(item.changeRatio * 100)}%</td>
                  <td style={{ padding: '10px 12px', color: 'var(--text-2)' }}>{WATER_TYPE_LABEL[item.waterType]}</td>
                  <td style={{ padding: '10px 12px', color: item.dechlorinated ? 'var(--ok)' : 'var(--warn)' }}>{item.dechlorinated ? '是' : '否'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <WaterChangeFormDrawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        onSaved={() => setLocalKey((v) => v + 1)}
        tankVolumeL={tankVolumeL}
      />
    </div>
  );
}

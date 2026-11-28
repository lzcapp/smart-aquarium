/** 周报视图：周选择器、水温区间、水质、维护完成、健康分趋势、新增记录。 */
import { useState } from 'react';
import { Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import Panel from '@/components/common/Panel';
import Loading from '@/components/common/Loading';
import EmptyState from '@/components/common/EmptyState';
import { useApi } from '@/hooks/useApi';
import { useMediaQuery } from '@/hooks/useMediaQuery';
import reportsApi, { type MetricStats, type WeeklyReport as WeeklyReportData } from '@/api/reports';
import { MAINTENANCE_LABEL, type MaintenanceType } from '@/types/maintenance';
import { formatNumber } from '@/utils/format';

/** 单个指标统计行。 */
function StatBlock({ label, unit, stats }: { label: string; unit: string; stats: MetricStats | null }) {
  const value = stats && stats.count > 0 ? `${formatNumber(stats.min, 1)}–${formatNumber(stats.max, 1)}` : '—';
  return (
    <div style={{ padding: '12px 14px', border: '1px solid var(--line)', borderRadius: 'var(--radius)' }}>
      <div style={{ fontSize: 11, color: 'var(--text-3)' }}>{label}</div>
      <div className="tnum" style={{ fontSize: 18, marginTop: 4 }}>
        {value}
        {stats && stats.count > 0 ? <span style={{ fontSize: 11, color: 'var(--text-3)' }}> {unit}</span> : null}
      </div>
      <div style={{ fontSize: 10, color: 'var(--text-3)', marginTop: 4 }}>
        {stats && stats.count > 0 ? `均值 ${formatNumber(stats.avg, 1)} · ${stats.count} 条` : '本周无真实数据'}
      </div>
    </div>
  );
}

export default function WeeklyReport() {
  const { isMobile } = useMediaQuery();
  const [offset, setOffset] = useState(0);
  const report = useApi<WeeklyReportData>(() => reportsApi.weekly({ offset }), [offset]);

  if (report.loading) {
    return <Loading lines={6} />;
  }
  if (!report.data) {
    return <EmptyState text="周报加载失败" />;
  }

  const data = report.data;
  const byType = data.maintenance.byType ?? {};
  const trend = data.healthScoreTrend.map((item) => ({ ...item, label: item.date.slice(5) }));

  return (
    <div>
      <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 16, flexWrap: 'wrap' }}>
        <button
          type="button"
          onClick={() => setOffset((value) => value + 1)}
          style={{ minHeight: 44, minWidth: 44, background: 'transparent', border: '1px solid var(--line)', borderRadius: 'var(--radius)', color: 'var(--text-2)', cursor: 'pointer' }}
        >
          ‹
        </button>
        <span style={{ fontSize: 13 }}>
          {data.period.weekLabel} · {data.period.from} ~ {data.period.to}
        </span>
        <button
          type="button"
          onClick={() => setOffset((value) => Math.max(0, value - 1))}
          disabled={offset === 0}
          style={{ minHeight: 44, minWidth: 44, background: 'transparent', border: '1px solid var(--line)', borderRadius: 'var(--radius)', color: offset === 0 ? 'var(--text-3)' : 'var(--text-2)', cursor: offset === 0 ? 'default' : 'pointer' }}
        >
          ›
        </button>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: 'var(--gap-card)', marginBottom: 'var(--gap-section)' }}>
        <StatBlock label="水温" unit="°C" stats={data.waterTemp} />
        <StatBlock label="pH" unit="" stats={data.waterQuality.PH ?? null} />
        <StatBlock label="TDS" unit="ppm" stats={data.waterQuality.TDS ?? null} />
        <StatBlock label="氨氮" unit="mg/L" stats={data.waterQuality.NH3 ?? null} />
        <StatBlock label="亚硝酸盐" unit="mg/L" stats={data.waterQuality.NO2 ?? null} />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: isMobile ? '1fr' : '1fr 1fr', gap: 'var(--gap-card)', marginBottom: 'var(--gap-section)' }}>
        <Panel>
          <div style={{ fontSize: 10, letterSpacing: 2, color: 'var(--text-3)', marginBottom: 10 }}>MAINTENANCE / 维护</div>
          <div className="tnum" style={{ fontSize: 26, fontFamily: 'var(--serif)' }}>{data.maintenance.completed}</div>
          <div style={{ fontSize: 11, color: 'var(--text-3)', marginBottom: 12 }}>本周完成 {data.maintenance.completed} 次 · 逾期转正 {data.maintenance.overdueEnded} 项</div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
            {Object.entries(byType).length === 0 && <span style={{ fontSize: 12, color: 'var(--text-3)' }}>本周暂无维护记录</span>}
            {Object.entries(byType).map(([type, count]) => (
              <span key={type} style={{ fontSize: 11, padding: '3px 8px', border: '1px solid var(--line)', borderRadius: 'var(--radius)', color: 'var(--text-2)' }}>
                {MAINTENANCE_LABEL[type as MaintenanceType] ?? type} × {count}
              </span>
            ))}
          </div>
        </Panel>

        <Panel>
          <div style={{ fontSize: 10, letterSpacing: 2, color: 'var(--text-3)', marginBottom: 10 }}>CREATURES / 生物</div>
          <div className="tnum" style={{ fontSize: 26, fontFamily: 'var(--serif)' }}>{data.creatures.active}</div>
          <div style={{ fontSize: 11, color: 'var(--text-3)' }}>活跃尾数 · 总 {data.creatures.total} 尾</div>
          <div style={{ fontSize: 12, color: 'var(--text-2)', marginTop: 10 }}>
            本周新增 {data.creatures.added} · 移出 {data.creatures.removed}
          </div>
          <div style={{ fontSize: 12, color: 'var(--text-3)', marginTop: 10 }}>
            新增读数 {data.readingsAdded} 条 · 异常 {data.anomaliesCount} 个
          </div>
        </Panel>
      </div>

      <Panel>
        <div style={{ fontSize: 10, letterSpacing: 2, color: 'var(--text-3)', marginBottom: 12 }}>HEALTH TREND / 健康分趋势</div>
        <div className="touch-scroll" style={{ overflowX: 'auto' }}>
          <div style={{ minWidth: isMobile ? 520 : '100%', height: 200 }}>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={trend} margin={{ top: 8, right: 12, bottom: 4, left: -12 }}>
                <XAxis dataKey="label" tick={{ fontSize: 10, fill: 'var(--text-3)' }} stroke="var(--line)" />
                <YAxis domain={[0, 100]} tick={{ fontSize: 10, fill: 'var(--text-3)' }} stroke="var(--line)" />
                <Tooltip
                  contentStyle={{ background: 'var(--surface-2)', border: '1px solid var(--line)', borderRadius: 'var(--radius)', fontSize: 12 }}
                  formatter={(value) => [value === null || value === undefined ? '无数据' : value, '健康分']}
                />
                <Line type="monotone" dataKey="score" stroke="var(--accent)" strokeWidth={2} dot={{ r: 2, fill: 'var(--accent)' }} connectNulls={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </Panel>
    </div>
  );
}

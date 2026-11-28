import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { dashboardApi } from '@/api/dashboard';
import { maintenanceApi } from '@/api/maintenance';
import { readingsApi } from '@/api/readings';
import SectionHeading from '@/components/layout/SectionHeading';
import Panel from '@/components/common/Panel';
import StatCard from '@/components/common/StatCard';
import StatusDot from '@/components/common/StatusDot';
import Loading from '@/components/common/Loading';
import TodayTasks from '@/components/maintenance/TodayTasks';
import TrendChart, { type TrendDays } from '@/components/charts/TrendChart';
import HealthScoreCard from '@/components/dashboard/HealthScoreCard';
import TimelineList from '@/components/timeline/TimelineList';
import { useApi } from '@/hooks/useApi';
import { useMediaQuery } from '@/hooks/useMediaQuery';
import { useAppStore } from '@/store/useAppStore';
import { useMetricStore } from '@/store/useMetricStore';
import { formatNumber, sourceLabel } from '@/utils/format';
import { QUALITY_LABEL } from '@/types/reading';
import type { MaintenanceTask } from '@/types/maintenance';

/** 01 仪表盘总览（默认落地页）。 */
export default function DashboardPage() {
  const navigate = useNavigate();
  const { isDesktop, isMobile } = useMediaQuery();
  const [days, setDays] = useState<TrendDays>(7);
  const [group, setGroup] = useState('TANK');
  const dictionary = useMetricStore((state) => state.dictionary);
  const labelOf = useMetricStore((state) => state.labelOf);
  const status = useAppStore((state) => state.sourceStatus);
  const refreshStatus = useAppStore((state) => state.refreshStatus);
  const pushToast = useAppStore((state) => state.pushToast);

  const summary = useApi(() => dashboardApi.summary(), []);
  const trend = useApi(() => readingsApi.trend({ days }), [days]);

  const checkIn = async (task: MaintenanceTask) => {
    try {
      const result = await maintenanceApi.checkIn(task.id, { doneOn: undefined });
      pushToast(`已打卡，下次到期：${result.task.nextDueOn}`, 'success');
      await summary.refetch();
    } catch (reason) {
      pushToast(reason instanceof Error ? reason.message : '打卡失败', 'error');
    }
  };

  if (summary.loading) {
    return <Panel><Loading lines={6} /></Panel>;
  }

  if (!summary.data) {
    return (
      <Panel>
        <div style={{ color: 'var(--text-2)', fontSize: 13 }}>
          数据加载失败：{summary.error ?? '未知错误'}。请确认后端服务已启动。
        </div>
      </Panel>
    );
  }

  const { metrics, todayTasks, devices, alerts } = summary.data;
  const targetBand = trend.data?.targetBand ?? { min: 23, max: 24, unit: '°C' };
  const definitions = trend.data?.definitions ?? [];
  const groupDefinitions = dictionary.groups.find((item) => item.key === group)?.metrics ?? [];
  const available = new Set((trend.data?.items ?? []).map((item) => item.metric));
  const metricKeys = groupDefinitions
    .filter((item) => !item.deprecated && available.has(item.key))
    .map((item) => item.key);
  const groupItems = (summary.data.metricGroups ?? []).find((item) => item.key === group)?.items ?? [];
  const formatReading = (item: (typeof groupItems)[number]) => {
    if (!item.reading) return '—';
    const numeric = Number(item.reading.value);
    return Number.isFinite(numeric) ? numeric.toFixed(item.unit === '' ? 2 : 1) : '—';
  };

  const mainColumn = (
    <>
      <SectionHeading number="01" title="今日概览" extra={<span style={{ fontSize: 10, color: 'var(--text-3)' }}>实时快照</span>} />
      <HealthScoreCard />
      <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--gap-card)', marginBottom: 'var(--gap-section)' }}>
        <div
          style={{
            background: 'var(--surface)',
            border: '1px solid rgba(200,164,92,.3)',
            borderRadius: 'var(--radius)',
            padding: '24px 26px',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', flexWrap: 'wrap', gap: 8 }}>
            <span style={{ fontSize: 12, color: 'var(--text-2)', letterSpacing: 2 }}>
              {labelOf('WATER_TEMP')} / WATER TEMP
            </span>
            <span style={{ fontSize: 10, color: 'var(--text-3)' }}>
              {sourceLabel(status?.activeSource)} · {QUALITY_LABEL[metrics.waterTempQuality as keyof typeof QUALITY_LABEL] ?? '—'}
            </span>
          </div>
          <div style={{ display: 'flex', alignItems: 'baseline', gap: 10, marginTop: 14 }}>
            <span className="tnum" style={{ fontFamily: 'var(--serif)', fontSize: 64, lineHeight: 1, color: 'var(--accent)' }}>
              {formatNumber(metrics.waterTemp, 1)}
            </span>
            <span style={{ fontSize: 15, color: 'var(--text-2)' }}>°C</span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginTop: 18 }}>
            <span style={{ fontSize: 10, color: 'var(--text-3)', whiteSpace: 'nowrap' }}>
              目标 {targetBand.min}–{targetBand.max}°C
            </span>
            <div style={{ flex: 1, height: 4, background: 'var(--surface-2)', borderRadius: 2, position: 'relative' }}>
              <div
                style={{
                  position: 'absolute',
                  left: '38%',
                  width: '24%',
                  top: 0,
                  bottom: 0,
                  background: 'rgba(200,164,92,.45)',
                }}
              />
            </div>
          </div>
          <div style={{ fontSize: 10, color: 'var(--text-3)', marginTop: 10 }}>
            {status?.isSimulation ? '演示数据：水温在目标带附近波动，不产生伪告警' : '真实来源数据'}
          </div>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: 'var(--gap-card)' }}>
          {group === 'TANK' ? (
            <>
              <StatCard label={labelOf('PH')} value={formatNumber(metrics.ph, 2)} hint="弱酸软水参考 6.0–6.8" color="var(--ph)" />
              <StatCard label={labelOf('TDS')} value={formatNumber(metrics.tds, 0)} unit="ppm" hint="总溶解固体" color="var(--tds)" />
              <StatCard label="活跃鱼只" value={metrics.fishCount} unit="尾" hint="来自生物档案" />
            </>
          ) : (
            <>
              {groupItems.map((item) => (
                <StatCard
                  key={item.key}
                  label={item.label}
                  value={formatReading(item)}
                  unit={item.unit}
                  hint={item.quality ? `来源质量：${QUALITY_LABEL[item.quality as keyof typeof QUALITY_LABEL] ?? item.quality}` : undefined}
                  color={item.colorToken ? `var(${item.colorToken})` : undefined}
                />
              ))}
              {groupItems.length === 0 && (
                <StatCard label="暂无指标" value="—" hint="可在数据源设置页配置指标绑定" />
              )}
            </>
          )}
        </div>

        {alerts.length > 0 && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            {alerts.map((alert) => (
              <div
                key={`${alert.kind ?? 'THRESHOLD'}-${alert.code}-${alert.metric}`}
                style={{
                  border: `1px solid ${alert.level === 'DANGER' ? 'rgba(196,96,78,.45)' : 'rgba(217,164,65,.4)'}`,
                  borderRadius: 'var(--radius)',
                  padding: '10px 14px',
                  color: alert.level === 'DANGER' ? 'var(--danger)' : 'var(--warn)',
                  fontSize: 12,
                  display: 'flex',
                  alignItems: 'baseline',
                  gap: 8,
                  flexWrap: 'wrap',
                }}
              >
                <span
                  style={{
                    fontSize: 9,
                    letterSpacing: 1,
                    padding: '1px 6px',
                    border: '1px solid currentColor',
                    borderRadius: 'var(--radius)',
                    opacity: 0.8,
                  }}
                >
                  {alert.kind === 'ANOMALY' ? '基线' : '阈值'}
                </span>
                <span>{alert.message}</span>
              </div>
            ))}
          </div>
        )}
      </div>

      <SectionHeading number="02" title="水质趋势" extra={<span style={{ fontSize: 10, color: 'var(--text-3)' }}>按语义指标分组</span>} />
      <div
        className={isMobile ? 'touch-scroll' : undefined}
        style={{ display: 'flex', gap: 20, marginBottom: 12, borderBottom: '1px solid var(--line)', flexWrap: isMobile ? 'nowrap' : 'wrap' }}
      >
        {dictionary.groups.map((item) => (
          <button
            key={item.key}
            type="button"
            onClick={() => setGroup(item.key)}
            style={{
              background: 'transparent',
              border: 'none',
              borderBottom: group === item.key ? '2px solid var(--accent)' : '2px solid transparent',
              color: group === item.key ? 'var(--accent)' : 'var(--text-3)',
              padding: '8px 2px',
              cursor: 'pointer',
              fontSize: 13,
              whiteSpace: 'nowrap',
              flexShrink: 0,
            }}
          >
            {item.label}
          </button>
        ))}
      </div>
      <Panel style={{ marginBottom: 'var(--gap-section)' }}>
        {trend.loading ? (
          <Loading lines={4} />
        ) : (
          <TrendChart
            readings={trend.data?.items ?? []}
            targetBand={targetBand}
            days={days}
            onDaysChange={(value) => setDays(value)}
            metricKeys={metricKeys}
            definitions={definitions}
          />
        )}
      </Panel>

      <SectionHeading number="03" title="设备状态" />
      <Panel>
        {devices.length === 0 ? (
          <div style={{ color: 'var(--text-3)', fontSize: 12 }}>当前数据源未发现设备</div>
        ) : (
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
            {devices.map((device) => (
              <button
                key={device.id}
                type="button"
                onClick={() => navigate('/devices')}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 10,
                  padding: '10px 14px',
                  minWidth: 160,
                  border: '1px solid var(--line)',
                  borderRadius: 'var(--radius)',
                  background: 'var(--surface-2)',
                  color: 'var(--text)',
                  cursor: 'pointer',
                  textAlign: 'left',
                }}
              >
                <StatusDot state={device.online} label="" />
                <span style={{ fontSize: 12 }}>{device.name}</span>
              </button>
            ))}
          </div>
        )}
      </Panel>
    </>
  );

  const sideColumn = (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--gap-card)' }}>
      <Panel>
        <TodayTasks tasks={todayTasks} onCheckIn={(task) => void checkIn(task)} />
      </Panel>
      <Panel>
        <div style={{ fontSize: 10, letterSpacing: 2, color: 'var(--text-3)', marginBottom: 10 }}>TIMELINE / 最近动态</div>
        <TimelineList limit={5} />
      </Panel>
      <Panel>
        <div style={{ fontSize: 10, letterSpacing: 2, color: 'var(--text-3)', marginBottom: 10 }}>SOURCE / 数据源</div>
        <div style={{ fontSize: 13, color: status?.isSimulation ? 'var(--accent)' : 'var(--ok)' }}>
          {status?.isSimulation ? '演示模式 · 仿真数据' : sourceLabel(status?.activeSource)}
        </div>
        <div style={{ fontSize: 11, color: 'var(--text-3)', marginTop: 6 }}>
          {status?.degradedReason ?? (status ? `更新于 ${new Date(status.updatedAt).toLocaleTimeString('zh-CN')}` : '检测中…')}
        </div>
        <button
          type="button"
          onClick={() => {
            void refreshStatus();
            void summary.refetch();
          }}
          style={{ marginTop: 12, background: 'transparent', border: '1px solid var(--line)', color: 'var(--text-2)', borderRadius: 'var(--radius)', padding: '4px 12px', fontSize: 11, cursor: 'pointer' }}
        >
          刷新状态
        </button>
      </Panel>
    </div>
  );

  if (!isDesktop) {
    return (
      <div>
        {mainColumn}
        <div style={{ marginTop: 'var(--gap-section)' }}>{sideColumn}</div>
      </div>
    );
  }

  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) 300px', gap: 28, alignItems: 'start' }}>
      <div style={{ minWidth: 0 }}>{mainColumn}</div>
      <div style={{ minWidth: 0, position: 'sticky', top: 88 }}>{sideColumn}</div>
    </div>
  );
}

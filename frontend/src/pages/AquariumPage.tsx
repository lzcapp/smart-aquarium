import { useState } from 'react';
import SectionHeading from '@/components/layout/SectionHeading';
import Panel from '@/components/common/Panel';
import StatCard from '@/components/common/StatCard';
import Loading from '@/components/common/Loading';
import TrendChart, { type TrendDays } from '@/components/charts/TrendChart';
import EnergyChart from '@/components/charts/EnergyChart';
import WaterChangePanel from '@/components/water/WaterChangePanel';
import TankSettingsCard from '@/components/tank/TankSettingsCard';
import TimelineList from '@/components/timeline/TimelineList';
import { useApi } from '@/hooks/useApi';
import { useMediaQuery } from '@/hooks/useMediaQuery';
import { readingsApi } from '@/api/readings';
import { devicesApi } from '@/api/devices';
import { creaturesApi } from '@/api/creatures';
import { tanksApi } from '@/api/tanks';
import type { Tank } from '@/types/tank';
import { useAppStore } from '@/store/useAppStore';
import { formatDateTime, formatDay } from '@/utils/date';
import { METRIC_LABEL, SOURCE_LABEL } from '@/types/reading';
import { formatNumber } from '@/utils/format';

/** 02 鱼缸详情：环境快照、水质趋势、最近记录与耗电。 */
export default function AquariumPage() {
  const [days, setDays] = useState<TrendDays>(30);
  const { isMobile } = useMediaQuery();
  const status = useAppStore((state) => state.sourceStatus);
  const trend = useApi(() => readingsApi.trend({ days }), [days]);
  const creatures = useApi(() => creaturesApi.list(), []);
  const tanks = useApi(() => tanksApi.list(), []);
  const tank: Tank | undefined = tanks.data?.items[0];
  const devices = useApi(() => devicesApi.list(), []);
  const firstDevice = devices.data?.items[0];
  const energy = useApi(
    () => devicesApi.energy(firstDevice?.id ?? 'sim-heater', 7),
    [firstDevice?.id ?? 'sim-heater']
  );

  const latestRows = (trend.data?.items ?? []).slice(-12).reverse();
  const latestOf = (metric: string) => {
    const items = (trend.data?.items ?? []).filter((item) => item.metric === metric);
    return items[items.length - 1]?.value ?? null;
  };

  if (trend.loading || creatures.loading || devices.loading) {
    return <Panel><Loading lines={6} /></Panel>;
  }

  const tankVolume = tank?.totalVolumeL ?? 60;

  return (
    <div>
      <SectionHeading number="01" title="鱼缸档案" extra={<span style={{ fontSize: 10, color: 'var(--text-3)' }}>{tank?.name ?? '主缸'} · {tankVolume}L</span>} />
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 'var(--gap-card)', marginBottom: 'var(--gap-section)' }}>
        <Panel>
          <div style={{ fontFamily: 'var(--serif)', fontSize: 21 }}>主缸 · 弱酸软水</div>
          <div style={{ color: 'var(--text-2)', fontSize: 12, marginTop: 12 }}>
            沉木 · 莫斯 · 陶瓷环
          </div>
          <div style={{ color: 'var(--text-3)', fontSize: 11, marginTop: 8 }}>
            生物档案 {(creatures.data?.stats.speciesCount ?? 0)} 个品种 ·
            活跃 {(creatures.data?.stats.activeCount ?? 0)} 尾
          </div>
        </Panel>
        <Panel>
          <div style={{ fontSize: 10, letterSpacing: 2, color: 'var(--text-3)', marginBottom: 12 }}>ENVIRONMENT / 环境快照</div>
          <div style={{ color: 'var(--text-2)', fontSize: 12 }}>
            水温 {formatNumber(latestOf('WATER_TEMP'), 1)}°C · pH {formatNumber(latestOf('PH'), 2)} · TDS {formatNumber(latestOf('TDS'), 0)} ppm
          </div>
          <div style={{ color: status?.isSimulation ? 'var(--accent)' : 'var(--ok)', fontSize: 12, marginTop: 10 }}>
            来源：{status?.isSimulation ? '演示模式 · 仿真数据' : SOURCE_LABEL[status?.activeSource ?? 'MANUAL']}
          </div>
        </Panel>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: 'var(--gap-card)', marginBottom: 'var(--gap-section)' }}>
        <StatCard label="水温" value={formatNumber(latestOf('WATER_TEMP'), 1)} unit="°C" color="var(--temp)" />
        <StatCard label="pH" value={formatNumber(latestOf('PH'), 2)} color="var(--ph)" />
        <StatCard label="TDS" value={formatNumber(latestOf('TDS'), 0)} unit="ppm" color="var(--tds)" />
      </div>

      <SectionHeading number="02" title="水质趋势" />
      <Panel style={{ marginBottom: 'var(--gap-section)' }}>
        <TrendChart
          readings={trend.data?.items ?? []}
          targetBand={trend.data?.targetBand ?? { min: 23, max: 24, unit: '°C' }}
          days={days}
          onDaysChange={setDays}
          height={320}
        />
      </Panel>

      <SectionHeading number="03" title="最近记录" />
      <Panel style={{ marginBottom: 'var(--gap-section)', padding: isMobile ? 14 : 0, overflowX: isMobile ? 'hidden' : 'auto' }}>
        {isMobile ? (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {latestRows.map((row, index) => (
              <div
                key={`${row.ts}-${row.metric}-${index}`}
                style={{ border: '1px solid var(--line)', borderRadius: 'var(--radius)', padding: '12px 14px', background: 'var(--surface-2)' }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', gap: 8 }}>
                  <span style={{ fontFamily: 'var(--serif)', fontSize: 16 }}>{METRIC_LABEL[row.metric]}</span>
                  <span className="tnum" style={{ fontSize: 18, color: 'var(--accent)' }}>{row.value}{row.unit}</span>
                </div>
                <div style={{ marginTop: 6, color: 'var(--text-2)' }}>
                  {formatDateTime(row.ts)} · {SOURCE_LABEL[row.source]}
                </div>
                {row.note && <div style={{ marginTop: 4, color: 'var(--text-3)' }}>{row.note}</div>}
              </div>
            ))}
            {latestRows.length === 0 && (
              <div style={{ padding: 24, color: 'var(--text-3)', textAlign: 'center' }}>暂无记录</div>
            )}
          </div>
        ) : (
          <table style={{ width: '100%', borderCollapse: 'collapse', minWidth: 620, fontSize: 12 }}>
            <thead>
              <tr style={{ color: 'var(--text-3)', borderBottom: '1px solid var(--line)', textAlign: 'left' }}>
                {['时间', '指标', '数值', '来源', '备注'].map((header) => (
                  <th key={header} style={{ padding: '12px 18px', fontWeight: 400 }}>{header}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {latestRows.map((row, index) => (
                <tr key={`${row.ts}-${row.metric}-${index}`} style={{ borderBottom: '1px solid var(--line)' }}>
                  <td className="tnum" style={{ padding: '10px 18px', color: 'var(--text-2)' }}>{formatDateTime(row.ts)}</td>
                  <td style={{ padding: '10px 18px' }}>{METRIC_LABEL[row.metric]}</td>
                  <td className="tnum" style={{ padding: '10px 18px' }}>{row.value}{row.unit}</td>
                  <td style={{ padding: '10px 18px', color: 'var(--text-2)' }}>{SOURCE_LABEL[row.source]}</td>
                  <td style={{ padding: '10px 18px', color: 'var(--text-3)' }}>{row.note || '—'}</td>
                </tr>
              ))}
              {latestRows.length === 0 && (
                <tr><td colSpan={5} style={{ padding: 24, color: 'var(--text-3)', textAlign: 'center' }}>暂无记录</td></tr>
              )}
            </tbody>
          </table>
        )}
      </Panel>

      <SectionHeading number="04" title="近 7 日耗电" />
      <Panel style={{ marginBottom: 'var(--gap-section)' }}>
        {firstDevice ? (
          <>
            <div style={{ fontSize: 11, color: 'var(--text-3)', marginBottom: 10 }}>
              {firstDevice.name} · {formatDay(new Date().toISOString().slice(0, 10))} 前 7 日
            </div>
            <EnergyChart points={energy.data?.points ?? []} />
          </>
        ) : (
          <div style={{ color: 'var(--text-3)', fontSize: 12 }}>暂无设备耗电数据</div>
        )}
      </Panel>

      <SectionHeading number="05" title="缸体设置" extra={<span style={{ fontSize: 10, color: 'var(--text-3)' }}>容积 / 目标水质带</span>} />
      <Panel style={{ marginBottom: 'var(--gap-section)' }}>
        {tank ? (
          <TankSettingsCard tank={tank} onSaved={() => void tanks.refetch()} />
        ) : (
          <div style={{ color: 'var(--text-3)', fontSize: 12 }}>加载缸体信息中…</div>
        )}
      </Panel>

      <SectionHeading number="06" title="换水记录" extra={<span style={{ fontSize: 10, color: 'var(--text-3)' }}>升数 / 水源 / 换水比例</span>} />
      <Panel style={{ marginBottom: 'var(--gap-section)' }}>
        <WaterChangePanel tankVolumeL={tankVolume} />
      </Panel>

      <SectionHeading number="07" title="最近动态" extra={<span style={{ fontSize: 10, color: 'var(--text-3)' }}>生物 / 换水 / 维护 / 读数</span>} />
      <Panel>
        <TimelineList limit={15} />
      </Panel>
    </div>
  );
}

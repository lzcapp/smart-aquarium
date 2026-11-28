import { useMemo } from 'react';
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceArea,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useMediaQuery } from '@/hooks/useMediaQuery';
import type { MetricDefinition } from '@/types/metric';
import type { Reading, TargetBand } from '@/types/reading';
import tokens from '@/theme/tokens';
import { chartTick } from '@/utils/date';

export type TrendDays = 7 | 30 | 90;

interface TrendChartProps {
  readings: Reading[];
  targetBand: TargetBand;
  days: TrendDays;
  onDaysChange: (days: TrendDays) => void;
  metricKeys?: string[];
  definitions?: MetricDefinition[];
  height?: number;
}

interface ChartRow {
  ts: string;
  label: string;
  [key: string]: string | number | undefined;
}

/** 趋势折线图：7/30/90 切换、字典驱动多指标、目标带与移动端点按 tooltip。 */
export default function TrendChart({
  readings,
  targetBand,
  days,
  onDaysChange,
  metricKeys,
  definitions = [],
  height = 280,
}: TrendChartProps) {
  const keys = useMemo(() => {
    if (metricKeys?.length) return metricKeys;
    return Array.from(new Set(readings.map((item) => item.metric))).filter(Boolean);
  }, [metricKeys, readings]);

  const rows = useMemo<ChartRow[]>(() => {
    const map = new Map<string, ChartRow>();
    for (const item of readings) {
      if (!keys.includes(item.metric)) continue;
      const row = map.get(item.ts) ?? { ts: item.ts, label: chartTick(item.ts) };
      row[item.metric] = item.value;
      map.set(item.ts, row);
    }
    return Array.from(map.values()).sort((a, b) => String(a.ts).localeCompare(String(b.ts)));
  }, [readings, keys]);

  const hasData = rows.length >= 2;
  const options: TrendDays[] = [7, 30, 90];
  const { isMobile } = useMediaQuery();

  const definitionOf = (key: string): MetricDefinition | undefined =>
    definitions.find((item) => item.key === key);
  const colorOf = (key: string): string => {
    const token = definitionOf(key)?.colorToken ?? '--accent';
    return `var(${token})`;
  };
  const labelOf = (key: string): string => definitionOf(key)?.label ?? key;
  const axisOf = (key: string): string => {
    const unit = definitionOf(key)?.unit;
    return unit === '' || unit === '%' ? 'secondary' : 'main';
  };
  const bandKey = keys.find((key) => definitionOf(key)?.targetBand);
  const band = bandKey ? definitionOf(bandKey)?.targetBand : null;

  return (
    <div style={{ minWidth: 0 }}>
      <div
        className={isMobile ? 'touch-scroll' : undefined}
        style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 12, flexWrap: isMobile ? 'nowrap' : 'wrap' }}
      >
        {options.map((value) => (
          <button
            key={value}
            type="button"
            onClick={() => onDaysChange(value)}
            className="tnum"
            style={{
              padding: '4px 12px',
              fontSize: 11,
              borderRadius: 'var(--radius)',
              border: `1px solid ${days === value ? 'rgba(200,164,92,.45)' : 'var(--line)'}`,
              color: days === value ? 'var(--accent)' : 'var(--text-3)',
              background: days === value ? 'rgba(200,164,92,.06)' : 'transparent',
              cursor: 'pointer',
              flexShrink: 0,
              whiteSpace: 'nowrap',
            }}
          >
            {value} 天
          </button>
        ))}
        <span style={{ marginLeft: 'auto', fontSize: 10, color: 'var(--text-3)', flexShrink: 0, whiteSpace: 'nowrap' }}>
          {band ? `目标带 ${band.min}–${band.max}${targetBand.unit}` : `${keys.length} 项指标`}
        </span>
      </div>

      {hasData ? (
        <div style={{ width: '100%', height, overflowX: 'auto' }}>
          <div style={{ minWidth: 560, height, touchAction: 'pan-x pan-y' }}>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={rows} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
                <CartesianGrid stroke={tokens.line} strokeDasharray="3 5" vertical={false} />
                <XAxis
                  dataKey="label"
                  tick={{ fill: tokens.text3, fontSize: 10 }}
                  axisLine={{ stroke: tokens.line }}
                  tickLine={false}
                  minTickGap={28}
                />
                <YAxis
                  yAxisId="main"
                  tick={{ fill: tokens.text3, fontSize: 10 }}
                  axisLine={false}
                  tickLine={false}
                  width={44}
                  domain={['auto', 'auto']}
                />
                <YAxis
                  yAxisId="secondary"
                  orientation="right"
                  domain={[0, 100]}
                  tick={{ fill: tokens.text3, fontSize: 10 }}
                  axisLine={false}
                  tickLine={false}
                  width={30}
                />
                {band && (
                  <ReferenceArea
                    yAxisId="main"
                    y1={band.min}
                    y2={band.max}
                    fill={tokens.temp}
                    fillOpacity={0.08}
                    strokeOpacity={0}
                  />
                )}
                <Tooltip
                  trigger={isMobile ? 'click' : 'hover'}
                  contentStyle={{
                    background: tokens.surface2,
                    border: `1px solid ${tokens.line}`,
                    borderRadius: tokens.radius,
                    fontSize: 12,
                  }}
                  labelStyle={{ color: tokens.text2 }}
                  formatter={(value: number, name: string) => [
                    `${Number(value).toFixed(2)}`,
                    labelOf(name),
                  ]}
                />
                {keys.map((key) => (
                  <Line
                    key={key}
                    yAxisId={axisOf(key)}
                    type="monotone"
                    dataKey={key}
                    name={key}
                    stroke={colorOf(key)}
                    strokeWidth={1.8}
                    dot={false}
                    activeDot={{ r: 4 }}
                    isAnimationActive={false}
                  />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      ) : (
        <div
          style={{
            height,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            color: 'var(--text-3)',
            fontSize: 12,
            border: '1px dashed var(--line)',
            borderRadius: 'var(--radius)',
          }}
        >
          至少需要 2 条记录才能绘制趋势
        </div>
      )}

      <div className={isMobile ? 'touch-scroll' : undefined} style={{ display: 'flex', gap: 16, marginTop: 10, fontSize: 10, color: 'var(--text-3)', flexWrap: isMobile ? 'nowrap' : 'wrap' }}>
        {keys.map((key) => (
          <span key={key} style={{ display: 'inline-flex', alignItems: 'center', gap: 6, flexShrink: 0 }}>
            <span style={{ width: 14, height: 2, background: colorOf(key) }} />
            {labelOf(key)}
          </span>
        ))}
      </div>
    </div>
  );
}

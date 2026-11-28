import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import tokens from '@/theme/tokens';
import type { EnergyPoint } from '@/types/device';

interface EnergyChartProps {
  points: EnergyPoint[];
  height?: number;
}

/** 近 7 日耗电柱状图。 */
export default function EnergyChart({ points, height = 220 }: EnergyChartProps) {
  if (!points.length) {
    return (
      <div style={{ height, display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text-3)', fontSize: 12 }}>
        暂无耗电数据
      </div>
    );
  }

  return (
    <div style={{ width: '100%', height, minWidth: 0 }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={points} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
          <CartesianGrid stroke={tokens.line} strokeDasharray="3 5" vertical={false} />
          <XAxis
            dataKey="date"
            tickFormatter={(value: string) => value.slice(5)}
            tick={{ fill: tokens.text3, fontSize: 10 }}
            axisLine={{ stroke: tokens.line }}
            tickLine={false}
          />
          <YAxis
            tick={{ fill: tokens.text3, fontSize: 10 }}
            axisLine={false}
            tickLine={false}
            width={44}
          />
          <Tooltip
            contentStyle={{
              background: tokens.surface2,
              border: `1px solid ${tokens.line}`,
              borderRadius: tokens.radius,
              fontSize: 12,
            }}
            formatter={(value: number) => [`${Number(value).toFixed(2)} kWh`, '耗电']}
          />
          <Bar dataKey="kwh" fill={tokens.accent} fillOpacity={0.65} radius={[2, 2, 0, 0]} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

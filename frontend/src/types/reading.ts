/** 指标记录与趋势类型。 */
/** 兼容别名：实际 key 从 /api/metrics/dictionary 读取，不再写死联合类型。 */
export type MetricType = string;
export type DataQuality = 'REAL' | 'SIMULATED' | 'MANUAL';
export type SourceKind = 'CLOUD' | 'LAN' | 'MANUAL' | 'SIMULATION';

export interface Reading {
  id?: number;
  metric: MetricType;
  value: number;
  unit: string;
  source: SourceKind;
  quality: DataQuality;
  ts: string;
  sourceDeviceId?: string | null;
  note?: string | null;
  propertyKey?: string | null;
  bindingId?: number | null;
}

export interface TargetBand {
  min: number;
  max: number;
  unit: string;
}

export interface TrendResponse {
  items: Reading[];
  targetBand: TargetBand;
  range: { from: string; to: string };
  definitions?: import('./metric').MetricDefinition[];
  groups?: import('./metric').MetricGroup[];
}

export interface LatestResponse {
  metrics: {
    waterTemp: Reading | null;
    ph: Reading | null;
    tds: Reading | null;
    [key: string]: Reading | null;
  };
}

export interface ReadingInput {
  metric: MetricType;
  value: number;
  unit?: string;
  ts?: string;
  note?: string;
}

export const METRIC_LABEL: Record<MetricType, string> = {
  WATER_TEMP: '水温',
  AIR_TEMP: '环境温度',
  HUMIDITY: '湿度',
  PH: 'pH',
  TDS: 'TDS',
  POWER_W: '功率',
  ENERGY_KWH: '耗电',
};

export const METRIC_COLOR: Record<MetricType, string> = {
  WATER_TEMP: 'var(--temp)',
  AIR_TEMP: 'var(--temp)',
  HUMIDITY: 'var(--ph)',
  PH: 'var(--ph)',
  TDS: 'var(--tds)',
  POWER_W: 'var(--accent)',
  ENERGY_KWH: 'var(--accent)',
};

export const SOURCE_LABEL: Record<SourceKind, string> = {
  CLOUD: '米家云端',
  LAN: '局域网',
  MANUAL: '手动录入',
  SIMULATION: '仿真数据',
};

export const QUALITY_LABEL: Record<DataQuality, string> = {
  REAL: '真实',
  SIMULATED: '仿真',
  MANUAL: '手动',
};

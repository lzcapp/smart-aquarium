/** 语义指标类型与离线兜底字典（与后端 metrics/registry.py 同源）。 */
export type MetricKey = string;

export interface MetricDefinition {
  key: MetricKey;
  label: string;
  unit: string;
  group: string;
  groupLabel: string;
  colorToken: string;
  targetBand?: { min: number; max: number } | null;
  referenceBand?: { min: number; max: number } | null;
  thresholds?: Record<string, number> | null;
  deprecated: boolean;
  canonicalKey?: string | null;
  aliases: string[];
  valueType?: 'NUMBER' | 'PERCENT' | 'ENUM' | 'DURATION';
  displayRule?: string;
  freshnessThresholdSec?: number;
  sourceHint?: string;
  isSystem?: boolean;
  enabled?: boolean;
  sortOrder?: number;
}

export interface MetricGroup {
  key: string;
  label: string;
  metrics: MetricDefinition[];
}

export interface MetricDictionary {
  version: string;
  groups: MetricGroup[];
  aliases: Record<string, string>;
}

export interface PropertyOption {
  key: string;
  label: string;
  unit: string;
  sampleValue: number | null;
}

export interface DeviceOption {
  id: string;
  name: string;
  properties: PropertyOption[];
}

export interface SourceOption {
  kind: 'CLOUD' | 'LAN' | 'MANUAL' | 'SIMULATION';
  name: string;
  configured: boolean;
  devices: DeviceOption[];
}

export interface BindingOptions {
  sources: SourceOption[];
  virtualProperties: string[];
}

export interface MetricBinding {
  id: number;
  semanticKey: MetricKey;
  sourceKind: SourceOption['kind'];
  sourceDeviceId: string | null;
  propertyKey: string;
  label: string | null;
  unit: string;
  scaleFactor: number;
  offset: number;
  enabled: boolean;
  priority: number;
  isPrimary: boolean;
  metricLabel?: string;
  group?: string;
}

export interface MetricBindingInput {
  semanticKey: MetricKey;
  sourceKind: SourceOption['kind'];
  sourceDeviceId?: string | null;
  propertyKey: string;
  label?: string | null;
  unit?: string | null;
  scaleFactor?: number;
  offset?: number;
  enabled?: boolean;
  priority?: number;
  isPrimary?: boolean;
}

/** 字典接口失败时的兜底；业务渲染优先使用服务端字典。 */
export const FALLBACK_METRIC_DICTIONARY: MetricDictionary = {
  version: '1',
  aliases: { AIR_TEMP: 'INDOOR_TEMP', HUMIDITY: 'INDOOR_HUMIDITY' },
  groups: [
    {
      key: 'TANK',
      label: '鱼缸内',
      metrics: [
        { key: 'WATER_TEMP', label: '鱼缸水温', unit: '°C', group: 'TANK', groupLabel: '鱼缸内', colorToken: '--temp', targetBand: { min: 23, max: 24 }, referenceBand: { min: 22, max: 26 }, deprecated: false, aliases: [] },
        { key: 'PH', label: '酸碱度 pH', unit: '', group: 'TANK', groupLabel: '鱼缸内', colorToken: '--ph', referenceBand: { min: 6, max: 6.8 }, deprecated: false, aliases: [] },
        { key: 'TDS', label: '总溶解固体', unit: 'ppm', group: 'TANK', groupLabel: '鱼缸内', colorToken: '--tds', referenceBand: { min: 20, max: 60 }, deprecated: false, aliases: [] },
      ],
    },
    {
      key: 'INDOOR',
      label: '室内',
      metrics: [
        { key: 'INDOOR_TEMP', label: '室内温度', unit: '°C', group: 'INDOOR', groupLabel: '室内', colorToken: '--temp', referenceBand: { min: 18, max: 28 }, deprecated: false, aliases: ['AIR_TEMP'] },
        { key: 'INDOOR_HUMIDITY', label: '室内湿度', unit: '%', group: 'INDOOR', groupLabel: '室内', colorToken: '--ph', referenceBand: { min: 40, max: 70 }, deprecated: false, aliases: ['HUMIDITY'] },
      ],
    },
    {
      key: 'OUTDOOR',
      label: '室外',
      metrics: [
        { key: 'OUTDOOR_TEMP', label: '室外温度', unit: '°C', group: 'OUTDOOR', groupLabel: '室外', colorToken: '--temp', referenceBand: { min: -10, max: 40 }, deprecated: false, aliases: [] },
        { key: 'OUTDOOR_HUMIDITY', label: '室外湿度', unit: '%', group: 'OUTDOOR', groupLabel: '室外', colorToken: '--ph', referenceBand: { min: 30, max: 95 }, deprecated: false, aliases: [] },
      ],
    },
    {
      key: 'DEVICE',
      label: '设备',
      metrics: [
        { key: 'POWER_W', label: '设备功率', unit: 'W', group: 'DEVICE', groupLabel: '设备', colorToken: '--accent', deprecated: false, aliases: [] },
        { key: 'ENERGY_KWH', label: '耗电量', unit: 'kWh', group: 'DEVICE', groupLabel: '设备', colorToken: '--accent', deprecated: false, aliases: [] },
      ],
    },
    {
      key: 'CONSUMABLE',
      label: '耗材寿命',
      metrics: [
        { key: 'FILTER_LIFE_PERCENT', label: '滤芯剩余寿命', unit: '%', group: 'CONSUMABLE', groupLabel: '耗材寿命', colorToken: '--tds', deprecated: false, aliases: [], valueType: 'PERCENT', displayRule: 'progress', freshnessThresholdSec: 86400 },
        { key: 'FILTER_REMAINING_HOURS', label: '滤芯剩余时长', unit: 'h', group: 'CONSUMABLE', groupLabel: '耗材寿命', colorToken: '--accent', deprecated: false, aliases: [], valueType: 'NUMBER', displayRule: 'countdown', freshnessThresholdSec: 86400 },
      ],
    },
  ],
};

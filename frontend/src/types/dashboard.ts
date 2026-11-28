/** 仪表盘聚合类型。 */
import type { MaintenanceTask } from './maintenance';
import type { Device } from './device';
import type { Reading } from './reading';
import type { SourceStatus } from './datasource';

export interface Alert {
  level: 'WARN' | 'DANGER';
  code: string;
  kind: 'THRESHOLD' | 'ANOMALY';
  message: string;
  metric: string;
  value: number | null;
  delta?: number | null;
  detectedAt?: string | null;
}

export interface MetricSummary {
  waterTemp: number | null;
  ph: number | null;
  tds: number | null;
  fishCount: number;
  deviceOnlineCount: number;
  waterTempQuality?: string | null;
}

export interface DashboardSummary {
  metrics: MetricSummary;
  trend: Reading[];
  todayTasks: MaintenanceTask[];
  devices: Device[];
  alerts: Alert[];
  source: SourceStatus;
  generatedAt: string;
  metricGroups?: Array<{
    key: string;
    label: string;
    items: Array<{
      key: string;
      label: string;
      unit: string;
      group: string;
      colorToken: string;
      reading: import('./reading').Reading | null;
      quality: string | null;
    }>;
  }>;
  targetBands?: Record<string, { min: number; max: number }>;
}

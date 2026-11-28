/** 周报类型与 API。 */
import { apiGet } from './client';

export interface MetricStats {
  min: number | null;
  max: number | null;
  avg: number | null;
  count: number;
}

export interface WeeklyMaintenanceStats {
  total: number;
  byType: Record<string, number>;
  completed: number;
  overdueEnded: number;
}

export interface WeeklyCreatureStats {
  active: number;
  total: number;
  added: number;
  removed: number;
}

export interface DayScore {
  date: string;
  score: number | null;
}

export interface WeeklyReport {
  period: { from: string; to: string; weekLabel: string };
  waterTemp: MetricStats;
  waterQuality: Record<string, MetricStats | null>;
  maintenance: WeeklyMaintenanceStats;
  creatures: WeeklyCreatureStats;
  readingsAdded: number;
  healthScoreTrend: DayScore[];
  anomaliesCount: number;
  generatedAt: string;
}

export interface WeeklyReportParams {
  offset?: number;
  includeSimulated?: boolean;
}

export const reportsApi = {
  weekly: (params: WeeklyReportParams = {}) =>
    apiGet<WeeklyReport>('/reports/weekly', {
      offset: params.offset ?? 0,
      includeSimulated: params.includeSimulated ?? false,
    }),
};

export default reportsApi;

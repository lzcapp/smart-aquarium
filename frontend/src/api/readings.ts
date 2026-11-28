import { apiDelete, apiGet, apiPost } from './client';
import type {
  DataQuality,
  LatestResponse,
  MetricType,
  Reading,
  ReadingInput,
  SourceKind,
  TrendResponse,
} from '@/types/reading';

export interface TrendParams {
  [key: string]: unknown;
  metric?: MetricType;
  days?: 7 | 30 | 90;
  from?: string;
  to?: string;
  source?: SourceKind;
}

export const readingsApi = {
  trend: (params: TrendParams = {}) => apiGet<TrendResponse>('/readings', params),
  latest: (metrics: MetricType[] = ['WATER_TEMP', 'PH', 'TDS']) =>
    apiGet<LatestResponse>('/readings/latest', { metrics: metrics.join(',') }),
  create: (data: ReadingInput) => apiPost<Reading>('/readings', data),
  remove: (id: number) => apiDelete<{ deleted: boolean }>(`/readings/${id}`),
};

export const qualityLabel: Record<DataQuality, string> = {
  REAL: '真实',
  SIMULATED: '仿真',
  MANUAL: '手动',
};

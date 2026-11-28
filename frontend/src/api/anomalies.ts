/** 异常检测类型与 API。 */
import { apiGet, apiPost } from './client';

export interface Anomaly {
  code: string;
  name: string;
  kind: 'ANOMALY';
  level: 'WARN' | 'DANGER';
  metric: string;
  value: number | null;
  delta: number | null;
  detectedAt: string;
  message: string;
}

export interface AnomalyList {
  items: Anomaly[];
}

export interface AnomalyRecompute {
  items: Anomaly[];
  evaluatedAt: string;
}

export const anomaliesApi = {
  list: (hours = 168) => apiGet<AnomalyList>('/anomalies', { hours }),
  recompute: () => apiPost<AnomalyRecompute>('/anomalies/recompute'),
};

export default anomaliesApi;

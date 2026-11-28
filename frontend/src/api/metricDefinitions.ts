/** 配置驱动指标定义与分组 API。 */
import { apiDelete, apiGet, apiPost, apiPut } from './client';
import type { MetricDefinition, MetricGroup } from '@/types/metric';

export interface DefinitionsResponse {
  items: MetricDefinition[];
  groups: Array<MetricGroup & { isSystem?: boolean; sortOrder?: number }>;
}

export const metricDefinitionsApi = {
  list: (): Promise<DefinitionsResponse> => apiGet<DefinitionsResponse>('/metric-definitions'),

  create: (payload: Record<string, unknown>): Promise<MetricDefinition> =>
    apiPost<MetricDefinition>('/metric-definitions', payload),

  update: (key: string, payload: Record<string, unknown>): Promise<MetricDefinition> =>
    apiPut<MetricDefinition>(`/metric-definitions/${encodeURIComponent(key)}`, payload),

  remove: (key: string): Promise<{ deleted: boolean }> =>
    apiDelete<{ deleted: boolean }>(`/metric-definitions/${encodeURIComponent(key)}`),

  createGroup: (payload: Record<string, unknown>): Promise<MetricGroup> =>
    apiPost<MetricGroup>('/metric-groups', payload),

  removeGroup: (key: string): Promise<{ deleted: boolean }> =>
    apiDelete<{ deleted: boolean }>(`/metric-groups/${encodeURIComponent(key)}`),
};

export default metricDefinitionsApi;

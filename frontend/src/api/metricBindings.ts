import { apiDelete, apiGet, apiPost, apiPut } from './client';
import type {
  BindingOptions,
  MetricBinding,
  MetricBindingInput,
  MetricDictionary,
} from '@/types/metric';

export const metricBindingsApi = {
  dictionary: () => apiGet<MetricDictionary>('/metrics/dictionary'),
  list: () => apiGet<{ items: MetricBinding[] }>('/metric-bindings'),
  options: () => apiGet<BindingOptions>('/metric-bindings/options'),
  create: (data: MetricBindingInput) => apiPost<MetricBinding>('/metric-bindings', data),
  update: (id: number, data: Partial<MetricBindingInput>) =>
    apiPut<MetricBinding>(`/metric-bindings/${id}`, data),
  remove: (id: number) => apiDelete<{ deleted: boolean }>(`/metric-bindings/${id}`),
  setPrimary: (id: number) => apiPost<MetricBinding>(`/metric-bindings/${id}/set-primary`, {}),
  reset: () => apiPost<{ items: MetricBinding[] }>('/metric-bindings/reset', {}),
};

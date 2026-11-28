/** 换水事件 API。 */
import { apiDelete, apiGet, apiPost, apiPut } from './client';
import type { WaterChange, WaterChangeInput, WaterChangeList } from '@/types/waterChange';

export interface WaterListParams {
  type?: string;
  from?: string;
  to?: string;
  limit?: number;
  cursor?: string;
}

export const waterChangesApi = {
  list: (params: WaterListParams = {}) =>
    apiGet<WaterChangeList>('/water-changes', { ...params }),
  create: (data: WaterChangeInput) => apiPost<WaterChange>('/water-changes', data),
  update: (id: number, data: Partial<WaterChangeInput>) =>
    apiPut<WaterChange>(`/water-changes/${id}`, data),
  remove: (id: number) => apiDelete<{ deleted: boolean }>(`/water-changes/${id}`),
};

export default waterChangesApi;

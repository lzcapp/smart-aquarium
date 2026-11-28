/** 生物事件 API。 */
import { apiDelete, apiGet, apiPost, apiPut } from './client';
import type { LivestockEvent, LivestockEventInput, LivestockEventList } from '@/types/livestockEvent';

export interface LivestockListParams {
  type?: string;
  species?: string;
  from?: string;
  to?: string;
  limit?: number;
  cursor?: string;
}

export const livestockEventsApi = {
  list: (params: LivestockListParams = {}) =>
    apiGet<LivestockEventList>('/livestock-events', { ...params }),
  create: (data: LivestockEventInput) => apiPost<LivestockEvent>('/livestock-events', data),
  update: (id: number, data: Partial<LivestockEventInput>) =>
    apiPut<LivestockEvent>(`/livestock-events/${id}`, data),
  remove: (id: number) => apiDelete<{ deleted: boolean }>(`/livestock-events/${id}`),
};

export default livestockEventsApi;

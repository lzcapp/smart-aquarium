import { apiDelete, apiGet, apiPost, apiPut } from './client';
import type {
  CheckInResponse,
  MaintenanceInput,
  MaintenanceList,
  MaintenanceTask,
} from '@/types/maintenance';

export const maintenanceApi = {
  list: (view: 'pending' | 'all' = 'pending') => apiGet<MaintenanceList>('/maintenance', { view }),
  get: (id: number) => apiGet<MaintenanceTask>(`/maintenance/${id}`),
  create: (data: MaintenanceInput) => apiPost<MaintenanceTask>('/maintenance', data),
  update: (id: number, data: Partial<MaintenanceInput>) =>
    apiPut<MaintenanceTask>(`/maintenance/${id}`, data),
  remove: (id: number) => apiDelete<{ deleted: boolean }>(`/maintenance/${id}`),
  checkIn: (id: number, data?: { doneOn?: string; note?: string; creature?: unknown }) =>
    apiPost<CheckInResponse>(`/maintenance/${id}/check-in`, data ?? {}),
};

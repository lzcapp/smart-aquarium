import { apiGet } from './client';
import type { DashboardSummary } from '@/types/dashboard';

export const dashboardApi = {
  summary: () => apiGet<DashboardSummary>('/dashboard/summary'),
};

import { apiDelete, apiGet, apiPost, apiPut } from './client';
import type { Creature, CreatureInput, CreatureList } from '@/types/creature';

export const creaturesApi = {
  list: (params?: { category?: string; status?: string }) =>
    apiGet<CreatureList>('/creatures', params),
  get: (id: number) => apiGet<Creature>(`/creatures/${id}`),
  create: (data: CreatureInput) => apiPost<Creature>('/creatures', data),
  update: (id: number, data: Partial<CreatureInput>) => apiPut<Creature>(`/creatures/${id}`, data),
  remove: (id: number) => apiDelete<{ deleted: boolean }>(`/creatures/${id}`),
};

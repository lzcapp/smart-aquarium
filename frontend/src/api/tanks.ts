/** 鱼缸 API。 */
import { apiDelete, apiGet, apiPost, apiPut } from './client';
import type { Tank, TankInput, TankList } from '@/types/tank';

export const tanksApi = {
  list: () => apiGet<TankList>('/tanks'),
  create: (data: TankInput) => apiPost<Tank>('/tanks', data),
  update: (id: number, data: Partial<TankInput>) => apiPut<Tank>(`/tanks/${id}`, data),
  remove: (id: number) => apiDelete<{ deleted: boolean }>(`/tanks/${id}`),
};

export default tanksApi;

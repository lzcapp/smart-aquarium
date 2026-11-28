/** 统一时间线 API。 */
import { apiGet } from './client';
import type { TimelineParams, TimelineResponse } from '@/types/timeline';

export const timelineApi = {
  list: (params: TimelineParams = {}) => apiGet<TimelineResponse>('/timeline', { ...params }),
};

export default timelineApi;

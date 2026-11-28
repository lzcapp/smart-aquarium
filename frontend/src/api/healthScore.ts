/** 健康分类型与 API。 */
import { apiGet } from './client';

export interface ScoreComponent {
  code: string;
  label: string;
  score: number;
  weight: number;
  maxScore: number;
  reason: string;
  metricKey?: string | null;
}

export interface HealthScore {
  score: number;
  grade: string;
  components: ScoreComponent[];
  evaluatedAt: string;
  source: 'REAL' | 'PARTIAL' | 'NO_DATA';
}

export const healthScoreApi = {
  get: () => apiGet<HealthScore>('/health-score'),
};

export default healthScoreApi;

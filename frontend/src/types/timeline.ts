/** 统一时间线类型。 */
export type TimelineType = 'LIVESTOCK' | 'WATER_CHANGE' | 'MAINTENANCE' | 'READING';

export interface TimelineItem {
  id: string;
  type: TimelineType;
  typeLabel: string;
  occurredAt: string;
  title: string;
  summary: string;
  details: Record<string, unknown>;
  sourceQuality: string | null;
  legacy: boolean;
}

export interface TimelineResponse {
  items: TimelineItem[];
  nextCursor: string | null;
}

export interface TimelineParams {
  from?: string;
  to?: string;
  types?: string;
  cursor?: string;
  limit?: number;
}

export const TIMELINE_DOT_COLOR: Record<TimelineType, string> = {
  LIVESTOCK: 'var(--temp)',
  WATER_CHANGE: 'var(--ph)',
  MAINTENANCE: 'var(--accent)',
  READING: 'var(--tds)',
};

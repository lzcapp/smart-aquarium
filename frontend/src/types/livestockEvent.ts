/** 生物事件类型。 */
export type LivestockEventType = 'ADD' | 'REMOVE' | 'DEATH' | 'TRANSFER' | 'SICK' | 'RECOVER';
export type CreatureCategory = 'FISH' | 'PLANT' | 'SHRIMP' | 'SNAIL' | 'OTHER';

export interface LivestockEvent {
  id: number;
  tankId: number;
  creatureId: number | null;
  eventType: LivestockEventType;
  speciesName: string;
  category: string;
  count: number;
  sizeCm: number | null;
  unitPrice: number | null;
  eventDate: string;
  eventAt: string;
  reason: string | null;
  note: string | null;
  clientRequestId: string;
  maintenanceLogId: number | null;
  createdAt?: string | null;
}

export interface LivestockStats {
  totalAdded: number;
  avgSizeCm: number | null;
}

export interface LivestockEventList {
  items: LivestockEvent[];
  nextCursor: string | null;
  stats: LivestockStats;
}

export interface LivestockEventInput {
  clientRequestId: string;
  eventType: LivestockEventType;
  speciesName: string;
  category: CreatureCategory;
  count: number;
  sizeCm?: number | null;
  unitPrice?: number | null;
  eventDate?: string | null;
  reason?: string | null;
  note?: string | null;
  tankId?: number | null;
}

export const LIVESTOCK_EVENT_LABEL: Record<LivestockEventType, string> = {
  ADD: '加鱼/加草',
  REMOVE: '移出',
  DEATH: '死亡',
  TRANSFER: '转移',
  SICK: '生病',
  RECOVER: '康复',
};

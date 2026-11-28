/** 换水事件类型。 */
export type WaterEventType = 'CHANGE' | 'TOP_UP';
export type WaterType = 'TAP' | 'RO' | 'MINERAL' | 'AGED' | 'DEIONIZED' | 'OTHER';

export interface Additive {
  name: string;
  dose: number;
  unit: string;
}

export interface WaterChange {
  id: number;
  tankId: number;
  eventType: WaterEventType;
  volumeL: number;
  waterType: WaterType;
  waterTempC: number | null;
  dechlorinated: boolean;
  dechlorinatorProduct: string | null;
  additives: Additive[];
  phBefore: number | null;
  phAfter: number | null;
  tdsBefore: number | null;
  tdsAfter: number | null;
  eventAt: string;
  note: string | null;
  clientRequestId: string;
  maintenanceLogId: number | null;
  createdAt?: string | null;
  changeRatio: number;
  warning: string | null;
}

export interface WaterStats {
  totalVolumeL: number;
  changeCount: number;
}

export interface WaterChangeList {
  items: WaterChange[];
  nextCursor: string | null;
  stats: WaterStats;
}

export interface WaterChangeInput {
  clientRequestId: string;
  eventType?: WaterEventType;
  volumeL: number;
  waterType: WaterType;
  waterTempC?: number | null;
  dechlorinated?: boolean;
  dechlorinatorProduct?: string | null;
  additives?: Additive[];
  phBefore?: number | null;
  phAfter?: number | null;
  tdsBefore?: number | null;
  tdsAfter?: number | null;
  eventAt?: string | null;
  note?: string | null;
  tankId?: number | null;
  confirmLargeVolume?: boolean;
}

export const WATER_EVENT_LABEL: Record<WaterEventType, string> = {
  CHANGE: '换水',
  TOP_UP: '加水',
};

export const WATER_TYPE_LABEL: Record<WaterType, string> = {
  TAP: '自来水',
  RO: '纯水/RO',
  MINERAL: '矿泉水',
  AGED: '困水',
  DEIONIZED: '去离子水',
  OTHER: '其他',
};

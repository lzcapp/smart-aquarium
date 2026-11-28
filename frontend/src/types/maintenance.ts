/** 维护任务、打卡与时间线类型。 */
export type MaintenanceType =
  | 'FILTER_COTTON'
  | 'PRE_FILTER'
  | 'MAIN_MEDIA'
  | 'WATER_CHANGE'
  | 'FERTILIZE'
  | 'ADD_FISH'
  | 'ADD_PLANT'
  | 'TRIM'
  | 'EQUIPMENT'
  | 'MEDICATION'
  | 'REMOVE_FISH'
  | 'OTHER';
export type MaintenanceStatus = 'PENDING' | 'DONE' | 'OVERDUE';

export interface MaintenanceTask {
  id: number;
  title: string;
  type: MaintenanceType;
  lastDoneOn: string | null;
  intervalDays: number;
  nextDueOn: string;
  status: MaintenanceStatus;
  note: string | null;
  daysOverdue?: number;
}

export interface MaintenanceLog {
  id: number;
  taskId: number;
  doneOn: string;
  doneAt: string;
  previousDueOn: string | null;
  nextDueOn: string;
  eventType: string | null;
  metadata: Record<string, unknown> | null;
  note: string | null;
}

export interface MaintenanceStats {
  pending: number;
  overdue: number;
  doneThisWeek: number;
}

export interface MaintenanceList {
  items: MaintenanceTask[];
  stats: MaintenanceStats;
}

export interface CheckInResponse {
  task: MaintenanceTask;
  log: MaintenanceLog;
}

export interface MaintenanceInput {
  title: string;
  type: MaintenanceType;
  intervalDays: number;
  lastDoneOn?: string | null;
  nextDueOn: string;
  note?: string | null;
}

export const MAINTENANCE_LABEL: Record<MaintenanceType, string> = {
  FILTER_COTTON: '过滤棉',
  PRE_FILTER: '前置过滤',
  MAIN_MEDIA: '主桶滤材',
  WATER_CHANGE: '换水',
  FERTILIZE: '施肥',
  ADD_FISH: '加鱼',
  ADD_PLANT: '加水草',
  TRIM: '修剪水草',
  EQUIPMENT: '设备维护',
  MEDICATION: '用药治疗',
  REMOVE_FISH: '移出鱼只',
  OTHER: '其他',
};

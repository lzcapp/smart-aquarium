/** 生物档案类型。 */
export type CreatureCategory = 'FISH' | 'PLANT' | 'SHRIMP' | 'SNAIL' | 'OTHER';
export type CreatureStatus = 'ACTIVE' | 'SICK' | 'REMOVED' | 'DEAD';

export interface Creature {
  id: number;
  name: string;
  category: CreatureCategory;
  count: number;
  addedOn: string;
  status: CreatureStatus;
  note: string | null;
  unitPrice: number | null;
  createdAt?: string;
  updatedAt?: string;
}

export interface CreatureStats {
  speciesCount: number;
  totalCount: number;
  activeCount: number;
}

export interface CreatureList {
  items: Creature[];
  stats: CreatureStats;
}

export interface CreatureInput {
  name: string;
  category: CreatureCategory;
  count: number;
  addedOn: string;
  status?: CreatureStatus;
  note?: string | null;
  unitPrice?: number | null;
}

export const CATEGORY_LABEL: Record<CreatureCategory, string> = {
  FISH: '鱼类',
  PLANT: '水草',
  SHRIMP: '虾',
  SNAIL: '螺',
  OTHER: '其他',
};

export const STATUS_LABEL: Record<CreatureStatus, string> = {
  ACTIVE: '活跃',
  SICK: '生病',
  REMOVED: '已移出',
  DEAD: '死亡',
};

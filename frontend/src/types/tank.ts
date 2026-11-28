/** 鱼缸类型。 */
export interface Tank {
  id: number;
  name: string;
  totalVolumeL: number;
  setupOn: string | null;
  targetTempMin: number;
  targetTempMax: number;
  targetPhMin: number;
  targetPhMax: number;
  targetTdsMin: number;
  targetTdsMax: number;
  isDefault: boolean;
  createdAt?: string | null;
  updatedAt?: string | null;
}

export interface TankInput {
  name: string;
  totalVolumeL: number;
  setupOn?: string | null;
  targetTempMin?: number;
  targetTempMax?: number;
  targetPhMin?: number;
  targetPhMax?: number;
  targetTdsMin?: number;
  targetTdsMax?: number;
  isDefault?: boolean;
}

export interface TankList {
  items: Tank[];
}

import { apiGet, apiPut } from './client';

export interface SettingsData {
  alertRules: {
    waterTempMin: number;
    waterTempMax: number;
    powerMinW: number;
    powerMinMinutes: number;
  };
  sceneIds: string[];
  targetBand: { min: number; max: number; unit: string };
}

export const settingsApi = {
  get: () => apiGet<SettingsData>('/settings'),
  update: (data: Partial<SettingsData>) => apiPut<SettingsData>('/settings', data),
};

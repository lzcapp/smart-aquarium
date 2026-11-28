import { apiGet, apiPost } from './client';
import type {
  CommandResult,
  DeviceCommand,
  DeviceList,
  EnergyResponse,
} from '@/types/device';

export const devicesApi = {
  list: () => apiGet<DeviceList>('/devices'),
  energy: (deviceId: string, days = 7) =>
    apiGet<EnergyResponse>(`/devices/${encodeURIComponent(deviceId)}/energy`, { days }),
  command: (deviceId: string, command: DeviceCommand) =>
    apiPost<CommandResult>(`/devices/${encodeURIComponent(deviceId)}/command`, { command }),
  runScene: (sceneId: string) =>
    apiPost<CommandResult>(`/scenes/${encodeURIComponent(sceneId)}/run`, {}),
};

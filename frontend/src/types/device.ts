/** 设备与控制类型。 */
export type DeviceType = 'SMART_PLUG' | 'THERMOMETER' | 'FAN' | 'LIGHT' | 'FILTER';
export type DeviceCommand = 'ON' | 'OFF';
export type DeviceSource = 'CLOUD' | 'LAN' | 'MANUAL' | 'SIMULATION';

export interface Device {
  id: string;
  name: string;
  type: DeviceType;
  online: boolean;
  properties: Record<string, string | number | boolean | null>;
  source: DeviceSource;
  enabled: boolean;
  capabilities: string[];
}

export interface DeviceList {
  items: Device[];
  source: DeviceSource;
}

export interface CommandResult {
  ok: boolean;
  deviceId: string;
  command: string;
  message: string;
  executedAt: string;
  simulated: boolean;
}

export interface EnergyPoint {
  date: string;
  kwh: number;
}

export interface EnergyResponse {
  points: EnergyPoint[];
}

export const DEVICE_TYPE_LABEL: Record<DeviceType, string> = {
  SMART_PLUG: '智能插座',
  THERMOMETER: '温湿度计',
  FAN: '风扇',
  LIGHT: '缸灯',
  FILTER: '过滤器',
};

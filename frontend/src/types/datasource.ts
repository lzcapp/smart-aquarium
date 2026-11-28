/** 数据源状态与配置类型。 */
export type SourceKind = 'CLOUD' | 'LAN' | 'MANUAL' | 'SIMULATION';
export type SourceMode = 'AUTO' | 'CLOUD' | 'LAN' | 'MANUAL' | 'SIMULATION';
export type SourceHealthState = 'OK' | 'DEGRADED' | 'UNAVAILABLE';

export interface SourceCapabilities {
  readMetrics: boolean;
  readDevices: boolean;
  controlDevice: boolean;
  runScene: boolean;
  statistics: boolean;
}

export interface SourceDescriptor {
  kind: SourceKind;
  name: string;
  configured: boolean;
  health: SourceHealthState;
  detail: string;
  capabilities: SourceCapabilities;
}

export interface SourceStatus {
  mode: SourceMode;
  activeSource: SourceKind;
  sourceHealth: SourceHealthState;
  isSimulation: boolean;
  degradedReason: string | null;
  sources: SourceDescriptor[];
  updatedAt: string;
}

export interface TestResult {
  ok: boolean;
  detail: string;
  latencyMs: number;
  checkedAt: string;
}

export interface CredentialFields {
  userId?: string;
  ssecurity?: string;
  deviceId?: string;
  serviceToken?: string;
  lanDevicesJson?: string;
}

export interface CredentialPayload {
  kind: 'CLOUD' | 'LAN';
  fields: CredentialFields;
}

export interface CredentialSaveResult {
  savedKeys: string[];
  message: string;
}

export const SOURCE_KIND_LABEL: Record<SourceKind, string> = {
  CLOUD: '米家云端',
  LAN: '局域网 miIO',
  MANUAL: '手动录入',
  SIMULATION: '仿真数据',
};

export const SOURCE_MODE_LABEL: Record<SourceMode, string> = {
  AUTO: '自动选择',
  CLOUD: '仅云端',
  LAN: '仅局域网',
  MANUAL: '仅手动',
  SIMULATION: '仅仿真',
};

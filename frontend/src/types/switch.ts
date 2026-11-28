/** 自定义开关相关类型（v1.2：SWITCH/LEVEL/GAUGE 三种控制模式）。 */

export type ControlKind = 'SWITCH' | 'LEVEL' | 'GAUGE';

export interface SwitchOption {
  value: string | number;
  label: string;
}

export interface CustomSwitch {
  id: number;
  name: string;
  iconKey: string;
  category: string;
  controlKind: ControlKind;
  optionsJson: string | null;
  valueUnit: string | null;
  gaugeMetricKey: string | null;
  currentValue: string | number | null;
  currentValueLabel: string | null;
  sourceKind: string;
  externalId: string | null;
  configRef: string | null;
  stateProperty: string;
  powerProperty: string;
  freshnessThresholdSec: number;
  typicalPowerW: number;
  enabled: boolean;
  sortOrder: number;
  note: string | null;
  runtimeState: 'ON' | 'OFF' | 'UNKNOWN' | null;
  online: boolean;
  powerW: number | null;
  simulated: boolean;
  ageSeconds: number;
  stale: boolean;
  sourceLabel: string | null;
  options: SwitchOption[];
}

export interface SwitchCategory {
  key: string;
  label: string;
  iconKeys: string[];
  defaultControlMode: ControlKind;
  sortOrder?: number;
  enabled?: boolean;
  isSystem?: boolean;
}

export interface CommandResult {
  ok: boolean;
  deviceId: string;
  command: string;
  message: string;
  executedAt: string;
  simulated: boolean;
  requestedValue?: string | number | null;
  actualValue?: string | number | null;
  levelLabel?: string | null;
  mode?: ControlKind;
}

export interface SwitchCatalog {
  categories: SwitchCategory[];
  icons: Array<{ key: string; label: string }>;
  commandMapDefaults: Record<string, string>;
}

export interface SwitchOptionSource {
  kind: string;
  name: string;
  configured: boolean;
  devices: Array<{ id: string; name: string; properties: Array<{ key: string; label: string; unit: string; sampleValue: number | null }> }>;
}

export interface SwitchOptions {
  sources: SwitchOptionSource[];
  virtualProperties: unknown[];
}

export const CONTROL_KIND_LABEL: Record<ControlKind, string> = {
  SWITCH: '开关',
  LEVEL: '档位',
  GAUGE: '量表',
};

export const RUNTIME_STATE_LABEL: Record<string, string> = {
  ON: '已开启',
  OFF: '已关闭',
  UNKNOWN: '未知',
};

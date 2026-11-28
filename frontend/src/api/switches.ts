/** 自定义开关 API：CRUD / 排序 / 控制 / 批量 / 目录 / 选项 / 导入。 */
import { apiDelete, apiGet, apiPost, apiPut } from './client';
import type {
  CommandResult,
  CustomSwitch,
  SwitchCatalog,
  SwitchOptions,
} from '@/types/switch';

export interface SwitchListResponse {
  items: CustomSwitch[];
  source: string;
  total: number;
}

export interface SwitchCreatePayload {
  name: string;
  iconKey?: string;
  category?: string;
  controlKind?: string;
  optionsJson?: string | null;
  valueUnit?: string | null;
  gaugeMetricKey?: string | null;
  sourceKind?: string;
  externalId?: string | null;
  configRef?: string | null;
  freshnessThresholdSec?: number;
  typicalPowerW?: number;
  enabled?: boolean;
  note?: string | null;
}

export const switchesApi = {
  /** 开关列表。 */
  list: (): Promise<SwitchListResponse> => apiGet<SwitchListResponse>('/custom-switches'),

  /** 分类目录与图标清单。 */
  catalog: (): Promise<SwitchCatalog> => apiGet<SwitchCatalog>('/custom-switches/catalog'),

  /** 可绑定选项（无凭证为空）。 */
  options: (): Promise<SwitchOptions> => apiGet<SwitchOptions>('/custom-switches/options'),

  /** 新增开关。 */
  create: (payload: SwitchCreatePayload): Promise<CustomSwitch> =>
    apiPost<CustomSwitch>('/custom-switches', payload),

  /** 编辑开关。 */
  update: (id: number, payload: Partial<SwitchCreatePayload>): Promise<CustomSwitch> =>
    apiPut<CustomSwitch>(`/custom-switches/${id}`, payload),

  /** 删除开关。 */
  remove: (id: number): Promise<{ deleted: boolean }> =>
    apiDelete<{ deleted: boolean }>(`/custom-switches/${id}`),

  /** 重新排序（完整 id 顺序）。 */
  reorder: (ids: number[]): Promise<SwitchListResponse> =>
    apiPost<SwitchListResponse>('/custom-switches/reorder', { ids }),

  /** 下发控制。 */
  command: (
    id: number,
    command: string,
    value?: string | number | null
  ): Promise<CommandResult> =>
    apiPost<CommandResult>(`/custom-switches/${id}/command`, { command, value }),

  /** 批量控制。 */
  batch: (command: string, ids: number[], value?: string | number | null): Promise<{
    results: Array<{ id: number; ok: boolean; simulated: boolean; message: string }>;
    succeeded: number;
    failed: number;
  }> => apiPost('/custom-switches/batch', { command, ids, value }),

  /** 从已发现真实设备导入。 */
  importDevices: (sourceKind = 'CLOUD', devices?: string[]): Promise<{
    items: CustomSwitch[];
    imported: number;
    skipped: number;
  }> => apiPost('/custom-switches/import', { sourceKind, devices }),
};

export default switchesApi;

/** 指标字典与绑定的运行时缓存：服务端字典优先，失败时降级到内置常量。 */
import { create } from 'zustand';
import { metricBindingsApi } from '@/api/metricBindings';
import {
  FALLBACK_METRIC_DICTIONARY,
  type BindingOptions,
  type MetricBinding,
  type MetricDefinition,
  type MetricDictionary,
} from '@/types/metric';

interface MetricState {
  dictionary: MetricDictionary;
  dictionaryOffline: boolean;
  bindings: MetricBinding[];
  options: BindingOptions | null;
  loadDictionary: () => Promise<void>;
  refreshBindings: () => Promise<void>;
  refreshOptions: () => Promise<void>;
  labelOf: (key: string) => string;
  colorOf: (key: string) => string;
  definitionsOf: (group: string) => MetricDefinition[];
  definitionOf: (key: string) => MetricDefinition | undefined;
}

export const useMetricStore = create<MetricState>((set, get) => ({
  dictionary: FALLBACK_METRIC_DICTIONARY,
  dictionaryOffline: false,
  bindings: [],
  options: null,

  loadDictionary: async () => {
    try {
      const dictionary = await metricBindingsApi.dictionary();
      set({ dictionary, dictionaryOffline: false });
    } catch {
      set({ dictionary: FALLBACK_METRIC_DICTIONARY, dictionaryOffline: true });
    }
  },

  refreshBindings: async () => {
    try {
      const data = await metricBindingsApi.list();
      set({ bindings: data.items });
    } catch {
      set({ bindings: [] });
    }
  },

  refreshOptions: async () => {
    try {
      set({ options: await metricBindingsApi.options() });
    } catch {
      set({ options: null });
    }
  },

  labelOf: (key) => {
    const all = get().dictionary.groups.flatMap((group) => group.metrics);
    return all.find((item) => item.key === key)?.label ?? key;
  },

  colorOf: (key) => {
    const all = get().dictionary.groups.flatMap((group) => group.metrics);
    return `var(${all.find((item) => item.key === key)?.colorToken ?? '--accent'})`;
  },

  definitionsOf: (group) =>
    get().dictionary.groups.find((item) => item.key === group)?.metrics ?? [],

  definitionOf: (key) =>
    get().dictionary.groups.flatMap((group) => group.metrics).find((item) => item.key === key),
}));

export default useMetricStore;

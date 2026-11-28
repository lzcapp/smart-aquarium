/** 全局状态：数据源状态、主题与 toast；页面数据不放这里。 */
import { create } from 'zustand';
import { datasourceApi } from '@/api/datasource';
import type { SourceStatus } from '@/types/datasource';

export interface ToastMessage {
  id: number;
  message: string;
  severity: 'success' | 'error' | 'info';
}

interface AppState {
  sourceStatus: SourceStatus | null;
  isSimulation: boolean;
  theme: 'dark' | 'light';
  toasts: ToastMessage[];
  setSourceStatus: (status: SourceStatus) => void;
  refreshStatus: () => Promise<void>;
  toggleTheme: () => void;
  pushToast: (message: string, severity?: ToastMessage['severity']) => void;
  dismissToast: (id: number) => void;
}

let toastSeq = 0;

export const useAppStore = create<AppState>((set, get) => ({
  sourceStatus: null,
  isSimulation: true,
  theme: 'dark',
  toasts: [],

  setSourceStatus: (status) =>
    set({ sourceStatus: status, isSimulation: Boolean(status.isSimulation) }),

  refreshStatus: async () => {
    try {
      const status = await datasourceApi.status();
      get().setSourceStatus(status);
    } catch {
      // 轮询失败保留上一次状态，不打断用户操作
    }
  },

  toggleTheme: () => set((state) => ({ theme: state.theme === 'dark' ? 'light' : 'dark' })),

  pushToast: (message, severity = 'info') => {
    const id = ++toastSeq;
    set((state) => ({ toasts: [...state.toasts, { id, message, severity }] }));
    window.setTimeout(() => get().dismissToast(id), 4200);
  },

  dismissToast: (id) =>
    set((state) => ({ toasts: state.toasts.filter((item) => item.id !== id) })),
}));

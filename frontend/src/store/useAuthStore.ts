/** 认证状态：账户信息、内存 access token、启动静默刷新与登录/登出。 */
import { create } from 'zustand';
import authApi from '@/api/auth';
import { setAccessToken, setRefreshFailedHandler } from '@/api/tokenHolder';
import type { ChangePasswordPayload, LoginPayload, RegisterPayload, User } from '@/types/auth';

interface AuthState {
  user: User | null;
  ready: boolean;
  bootstrapping: boolean;
  login: (payload: LoginPayload) => Promise<User>;
  register: (payload: RegisterPayload) => Promise<User>;
  logout: () => Promise<void>;
  changePassword: (payload: ChangePasswordPayload) => Promise<void>;
  bootstrap: () => Promise<void>;
  clear: () => void;
}

export const useAuthStore = create<AuthState>((set, get) => ({
  user: null,
  ready: false,
  bootstrapping: false,

  login: async (payload) => {
    const result = await authApi.login(payload);
    setAccessToken(result.accessToken);
    set({ user: result.user, ready: true });
    return result.user;
  },

  register: async (payload) => {
    const result = await authApi.register(payload);
    setAccessToken(result.accessToken);
    set({ user: result.user, ready: true });
    return result.user;
  },

  logout: async () => {
    try {
      await authApi.logout();
    } finally {
      setAccessToken(null);
      set({ user: null, ready: true });
    }
  },

  changePassword: async (payload) => {
    await authApi.changePassword(payload);
    // 改密后旧令牌失效，重新静默刷新换取新令牌
    await get().bootstrap();
  },

  bootstrap: async () => {
    if (get().bootstrapping) {
      return;
    }
    set({ bootstrapping: true });
    try {
      const { accessToken } = await authApi.refresh();
      setAccessToken(accessToken);
      const user = await authApi.me();
      set({ user, ready: true });
    } catch {
      setAccessToken(null);
      set({ user: null, ready: true });
    } finally {
      set({ bootstrapping: false });
    }
  },

  clear: () => {
    setAccessToken(null);
    set({ user: null });
  },
}));

// 刷新彻底失败（refresh Cookie 过期/被撤销）时清空前端状态；路由守卫据此跳转登录。
setRefreshFailedHandler(() => {
  useAuthStore.getState().clear();
});

export default useAuthStore;

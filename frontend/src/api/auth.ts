/** 认证 API：登录/注册/刷新/登出/me/改密/csrf。ACCESS_TOKEN 只存内存，REFRESH 走 httpOnly Cookie。 */
import { apiGet, apiPost } from './client';
import type {
  ChangePasswordPayload,
  LoginPayload,
  LoginResult,
  RegisterPayload,
  RegisterResult,
  User,
} from '@/types/auth';

/** 使用独立 fetch 调用认证接口（避免 client 拦截器 401 自动 refresh 造成的递归）。 */
const BASE = import.meta.env.VITE_API_BASE_URL || '/api';

async function authFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(`${BASE}${path}`, {
    ...init,
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', ...(init.headers || {}) },
  });
  const body = (await response.json()) as { code: number; data: T; message: string };
  if (!response.ok || body.code !== 0) {
    throw new Error(body.message || '认证请求失败');
  }
  return body.data;
}

export const authApi = {
  /** 登录。 */
  login: (payload: LoginPayload): Promise<LoginResult> =>
    authFetch<LoginResult>('/auth/login', { method: 'POST', body: JSON.stringify(payload) }),

  /** 注册。 */
  register: (payload: RegisterPayload): Promise<RegisterResult> =>
    authFetch<RegisterResult>('/auth/register', { method: 'POST', body: JSON.stringify(payload) }),

  /** 静默刷新 access token（依赖 httpOnly refresh Cookie）。 */
  refresh: (): Promise<{ accessToken: string }> =>
    authFetch<{ accessToken: string }>('/auth/refresh', { method: 'POST' }),

  /** 登出并清除 Cookie。 */
  logout: (): Promise<{ ok: boolean }> =>
    authFetch<{ ok: boolean }>('/auth/logout', { method: 'POST' }),

  /** 当前账户。 */
  me: (): Promise<User> => apiGet<User>('/auth/me'),

  /** 修改密码。 */
  changePassword: (payload: ChangePasswordPayload): Promise<{ ok: boolean }> =>
    apiPost<{ ok: boolean }>('/auth/change-password', payload),

  /** 获取 CSRF token。 */
  csrf: (): Promise<{ csrfToken: string }> => apiGet<{ csrfToken: string }>('/auth/csrf'),
};

export default authApi;

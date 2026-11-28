import axios, {
  type AxiosError,
  type AxiosRequestConfig,
  type InternalAxiosRequestConfig,
} from 'axios';
import type { ApiResponse } from '@/types/api';
import { getAccessToken, notifyRefreshFailed, setAccessToken } from './tokenHolder';

/** 统一 API 错误对象。 */
export class ApiError extends Error {
  readonly code: number;

  constructor(message: string, code: number) {
    super(message);
    this.name = 'ApiError';
    this.code = code;
  }
}

type ErrorHandler = (message: string) => void;
let errorHandler: ErrorHandler | null = null;

/** 注册全局错误提示处理器（由 App 挂载到 store）。 */
export function setApiErrorHandler(handler: ErrorHandler | null): void {
  errorHandler = handler;
}

const baseURL = import.meta.env.VITE_API_BASE_URL || '/api';

/** 读取 CSRF Cookie（由 /api/auth/csrf 下发，非 httpOnly）。 */
function readCsrfCookie(): string {
  const match = document.cookie.match(/(?:^|;\s*)aquarium_csrf=([^;]*)/);
  return match ? decodeURIComponent(match[1]) : '';
}

const http = axios.create({
  baseURL,
  timeout: 15000,
  withCredentials: true,
  headers: { 'Content-Type': 'application/json' },
});

/** 请求拦截：注入 Bearer 与 CSRF 头。 */
http.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = getAccessToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  const csrf = readCsrfCookie();
  if (csrf) {
    config.headers['X-CSRF-Token'] = csrf;
  }
  return config;
});

/** 刷新令牌并发控制：共享同一个刷新 Promise，避免多个 401 同时刷新。 */
let refreshPromise: Promise<string> | null = null;

function refreshAccessToken(): Promise<string> {
  if (!refreshPromise) {
    refreshPromise = fetch(`${baseURL}/auth/refresh`, {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
    })
      .then(async (response) => {
        if (!response.ok) {
          throw new Error('refresh failed');
        }
        const body = (await response.json()) as ApiResponse<{ accessToken: string }>;
        if (body.code !== 0) {
          throw new Error(body.message || 'refresh failed');
        }
        setAccessToken(body.data.accessToken);
        return body.data.accessToken;
      })
      .finally(() => {
        refreshPromise = null;
      });
  }
  return refreshPromise;
}

/** 响应拦截：拆信封；401 时静默刷新一次并重放原请求。 */
http.interceptors.response.use(
  (response) => {
    if (response.config.responseType === 'blob') {
      return response.data as never;
    }
    const body = response.data as ApiResponse<unknown> | null;
    if (body && typeof body === 'object' && 'code' in body) {
      if (body.code === 0) {
        return body.data as never;
      }
      const error = new ApiError(body.message || '请求失败', body.code);
      errorHandler?.(error.message);
      return Promise.reject(error);
    }
    return body as never;
  },
  async (error: AxiosError<ApiResponse<unknown>>) => {
    const config = error.config as (AxiosRequestConfig & { _retried?: boolean }) | undefined;
    const status = error.response?.status;
    const code = error.response?.data?.code;

    // 未认证（401/6001）：尝试刷新一次后重放
    if ((status === 401 || code === 6001) && config && !config._retried) {
      config._retried = true;
      try {
        await refreshAccessToken();
        return http.request(config);
      } catch {
        setAccessToken(null);
        notifyRefreshFailed();
      }
    }

    let message = '网络请求失败，请检查后端服务是否已启动';
    let errorCode = 5001;
    if (error.response?.data && 'code' in error.response.data) {
      errorCode = error.response.data.code;
      message = error.response.data.message || message;
    }
    errorHandler?.(message);
    return Promise.reject(new ApiError(message, errorCode));
  },
);

/** GET 请求；拦截器已拆信封，此处显式收窄返回类型。 */
export function apiGet<T>(url: string, params?: Record<string, unknown>): Promise<T> {
  return http.get(url, { params }) as unknown as Promise<T>;
}

/** POST 请求。 */
export function apiPost<T>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<T> {
  return http.post(url, data, config) as unknown as Promise<T>;
}

/** PUT 请求。 */
export function apiPut<T>(url: string, data?: unknown): Promise<T> {
  return http.put(url, data) as unknown as Promise<T>;
}

/** DELETE 请求。 */
export function apiDelete<T>(url: string): Promise<T> {
  return http.delete(url) as unknown as Promise<T>;
}

/** 文件下载（保留原始响应，供导出使用）。 */
export function apiDownload(url: string, params?: Record<string, unknown>): Promise<Blob> {
  return http.get(url, { params, responseType: 'blob' }) as unknown as Promise<Blob>;
}

export default http;

/** 内存令牌持有者：access token 只存内存，刷新页面即失效并由 refresh Cookie 静默换发。 */
let accessToken: string | null = null;
let refreshFailedHandler: (() => void) | null = null;

/** 设置当前 access token。 */
export function setAccessToken(token: string | null): void {
  accessToken = token;
}

/** 读取当前 access token。 */
export function getAccessToken(): string | null {
  return accessToken;
}

/** 注册刷新失败处理器（通常是清空用户状态并跳转登录）。 */
export function setRefreshFailedHandler(handler: (() => void) | null): void {
  refreshFailedHandler = handler;
}

/** 通知刷新失败。 */
export function notifyRefreshFailed(): void {
  refreshFailedHandler?.();
}

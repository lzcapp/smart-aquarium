/** 账户与认证相关类型。 */

export interface User {
  id: number;
  email: string;
  displayName: string;
  isBootstrap: boolean;
  mustChangePassword: boolean;
  createdAt: string;
}

export interface LoginResult {
  user: User;
  accessToken: string;
  mustChangePassword: boolean;
}

export interface RegisterResult {
  user: User;
  accessToken: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface RegisterPayload {
  email: string;
  password: string;
  displayName: string;
}

export interface ChangePasswordPayload {
  oldPassword: string;
  newPassword: string;
}

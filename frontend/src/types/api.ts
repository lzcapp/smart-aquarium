/** 通用 API 类型。 */
export interface ApiResponse<T> {
  code: number;
  data: T;
  message: string;
}

export enum ErrorCode {
  OK = 0,
  INVALID_PARAM = 1001,
  NOT_FOUND = 2001,
  CONFLICT = 3001,
  SOURCE_UNAVAILABLE = 4001,
  INTERNAL = 5001,
}

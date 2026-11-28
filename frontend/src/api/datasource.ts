import { apiGet, apiPost, apiPut } from './client';
import type {
  CredentialPayload,
  CredentialSaveResult,
  SourceDescriptor,
  SourceKind,
  SourceMode,
  SourceStatus,
  TestResult,
} from '@/types/datasource';

export const datasourceApi = {
  status: () => apiGet<SourceStatus>('/status'),
  sources: () => apiGet<{ sources: SourceDescriptor[] }>('/datasource/sources'),
  test: (kind: SourceKind) => apiPost<TestResult>('/datasource/test', { kind }),
  setMode: (mode: SourceMode) => apiPut<SourceStatus>('/datasource/mode', { mode }),
  saveCredentials: (payload: CredentialPayload) =>
    apiPut<CredentialSaveResult>('/datasource/credentials', payload),
  refresh: () => apiPost<SourceStatus>('/datasource/refresh', {}),
};

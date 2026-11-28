/** 轻量请求 hook：管理 loading / error / data / refetch。 */
import { useCallback, useEffect, useRef, useState } from 'react';
import type { Dispatch, SetStateAction } from 'react';

export interface UseApiResult<T> {
  data: T | null;
  loading: boolean;
  error: string | null;
  refetch: () => Promise<T | null>;
  setData: Dispatch<SetStateAction<T | null>>;
}

export function useApi<T>(fetcher: () => Promise<T>, deps: unknown[] = []): UseApiResult<T> {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const fetcherRef = useRef(fetcher);
  fetcherRef.current = fetcher;
  const depsKey = JSON.stringify(deps);

  const refetch = useCallback(async (): Promise<T | null> => {
    setLoading(true);
    setError(null);
    try {
      const result = await fetcherRef.current();
      setData(result);
      return result;
    } catch (reason) {
      const message = reason instanceof Error ? reason.message : '数据加载失败';
      setError(message);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refetch();
    // depsKey 由调用方传入的依赖序列化得到
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [depsKey, refetch]);

  return { data, loading, error, refetch, setData };
}

export default useApi;

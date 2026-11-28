import { useEffect } from 'react';
import { RouterProvider } from 'react-router-dom';
import Toast from '@/components/common/Toast';
import router from '@/router';
import { setApiErrorHandler } from '@/api/client';
import { useAppStore } from '@/store/useAppStore';
import { useAuthStore } from '@/store/useAuthStore';
import { useMetricStore } from '@/store/useMetricStore';

/** 应用根：路由出口、主题属性、全局 toast、启动静默刷新与指标字典加载。 */
export default function App() {
  const theme = useAppStore((state) => state.theme);
  const pushToast = useAppStore((state) => state.pushToast);
  const bootstrap = useAuthStore((state) => state.bootstrap);
  const loadDictionary = useMetricStore((state) => state.loadDictionary);

  useEffect(() => {
    setApiErrorHandler((message) => pushToast(message, 'error'));
    void bootstrap();
    void loadDictionary();
    return () => setApiErrorHandler(null);
  }, [bootstrap, loadDictionary, pushToast]);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
  }, [theme]);

  return (
    <>
      <RouterProvider router={router} />
      <Toast />
    </>
  );
}

/** 路由守卫：启动静默刷新未完成显示加载态；未登录跳转 /login 并记录来源路径。 */
import { useEffect, type ReactNode } from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import Loading from '@/components/common/Loading';
import { useAuthStore } from '@/store/useAuthStore';

interface RequireAuthProps {
  children: ReactNode;
}

export default function RequireAuth({ children }: RequireAuthProps) {
  const location = useLocation();
  const user = useAuthStore((state) => state.user);
  const ready = useAuthStore((state) => state.ready);
  const bootstrap = useAuthStore((state) => state.bootstrap);

  useEffect(() => {
    if (!ready) {
      void bootstrap();
    }
  }, [ready, bootstrap]);

  if (!ready) {
    return (
      <div style={{ padding: 48 }}>
        <Loading lines={5} />
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }

  return <>{children}</>;
}

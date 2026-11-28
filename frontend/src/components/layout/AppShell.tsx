import { useEffect } from 'react';
import { Outlet } from 'react-router-dom';
import { setApiErrorHandler } from '@/api/client';
import { usePolling } from '@/hooks/usePolling';
import { useMediaQuery } from '@/hooks/useMediaQuery';
import { useAppStore } from '@/store/useAppStore';
import TopBar from './TopBar';
import SideNav from './SideNav';
import BottomTabBar from './BottomTabBar';

const POLL_MS = Number(import.meta.env.VITE_STATUS_POLL_MS || 15000);

/** 三栏 / 两栏 / 单栏自适应骨架。 */
export default function AppShell() {
  const { isDesktop, isMobile } = useMediaQuery();
  const refreshStatus = useAppStore((state) => state.refreshStatus);
  const pushToast = useAppStore((state) => state.pushToast);

  useEffect(() => {
    setApiErrorHandler((message) => pushToast(message, 'error'));
    void refreshStatus();
    return () => setApiErrorHandler(null);
  }, [pushToast, refreshStatus]);

  usePolling(refreshStatus, POLL_MS, true);

  return (
    <div style={{ minHeight: '100vh', background: 'var(--bg)', color: 'var(--text)' }}>
      <TopBar />
      <div style={{ display: 'flex', alignItems: 'stretch' }}>
        {!isMobile && <SideNav />}
        <main
          style={{
            flex: 1,
            minWidth: 0,
            padding: isMobile ? '18px 14px 90px' : '30px 32px 60px',
            maxWidth: isDesktop ? 1500 : '100%',
          }}
        >
          <Outlet />
        </main>
      </div>
      {isMobile && <BottomTabBar />}
    </div>
  );
}

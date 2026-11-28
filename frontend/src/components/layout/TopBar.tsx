import { IconButton, Tooltip } from '@mui/material';
import Brightness4Icon from '@mui/icons-material/Brightness4';
import Brightness7Icon from '@mui/icons-material/Brightness7';
import { useLocation } from 'react-router-dom';
import { useMediaQuery } from '@/hooks/useMediaQuery';
import { useAppStore } from '@/store/useAppStore';
import { NAV_ITEMS } from './SideNav';
import SourceBadge from './SourceBadge';
import AccountMenu from './AccountMenu';

/** 顶栏：产品名、页面标题、来源徽标与主题切换。 */
export default function TopBar() {
  const location = useLocation();
  const theme = useAppStore((state) => state.theme);
  const toggleTheme = useAppStore((state) => state.toggleTheme);
  const { isMobile } = useMediaQuery();
  const current = NAV_ITEMS.find((item) =>
    item.to === '/' ? location.pathname === '/' : location.pathname.startsWith(item.to)
  );

  return (
    <header
      style={{
        position: 'sticky',
        top: 0,
        zIndex: 30,
        height: 60,
        display: 'flex',
        alignItems: 'center',
        gap: isMobile ? 10 : 16,
        padding: isMobile ? '0 12px' : '0 22px',
        paddingTop: isMobile ? 'env(safe-area-inset-top, 0px)' : 0,
        background: 'var(--bg)',
        borderBottom: '1px solid var(--line)',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'baseline', gap: isMobile ? 0 : 12, minWidth: 0 }}>
        <span style={{ fontFamily: 'var(--serif)', fontSize: isMobile ? 15 : 16, letterSpacing: 1, whiteSpace: 'nowrap' }}>
          AQUARIUM
        </span>
        {!isMobile && <span style={{ color: 'var(--text-3)', fontSize: 11, whiteSpace: 'nowrap' }}>智慧鱼缸</span>}
      </div>
      {!isMobile && (
        <div style={{ flex: 1, minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', color: 'var(--text-2)', fontSize: 12 }}>
          {current?.label ?? '工作台'}
        </div>
      )}
      {isMobile && <div style={{ flex: 1 }} />}
      <SourceBadge />
      {!isMobile && (
        <Tooltip title={theme === 'dark' ? '切换浅色纸感主题' : '切换深色墨底主题'}>
          <IconButton size="small" onClick={toggleTheme} aria-label="切换主题">
            {theme === 'dark' ? <Brightness7Icon fontSize="small" /> : <Brightness4Icon fontSize="small" />}
          </IconButton>
        </Tooltip>
      )}
      <AccountMenu />
    </header>
  );
}

import { NavLink } from 'react-router-dom';
import { useMediaQuery } from '@/hooks/useMediaQuery';

export interface NavItem {
  to: string;
  number: string;
  label: string;
}

export const NAV_ITEMS: NavItem[] = [
  { to: '/', number: '01', label: '仪表盘总览' },
  { to: '/aquarium', number: '02', label: '鱼缸详情' },
  { to: '/creatures', number: '03', label: '生物档案' },
  { to: '/maintenance', number: '04', label: '维护中心' },
  { to: '/devices', number: '05', label: '设备控制' },
  { to: '/datasource', number: '06', label: '数据源设置' },
  { to: '/reports', number: '07', label: '周报' },
];

/** 左侧编号式导航；窄屏收窄为数字图标栏。 */
export default function SideNav() {
  const { isDesktop } = useMediaQuery();

  return (
    <nav
      aria-label="主导航"
      style={{
        width: isDesktop ? 212 : 60,
        flexShrink: 0,
        borderRight: '1px solid var(--line)',
        padding: isDesktop ? '28px 14px' : '28px 8px',
        background: 'var(--surface)',
        minHeight: 'calc(100vh - 60px)',
      }}
    >
      <div style={{ marginBottom: 28, paddingLeft: isDesktop ? 8 : 0, textAlign: isDesktop ? 'left' : 'center' }}>
        <span style={{ fontSize: 10, letterSpacing: 3, color: 'var(--text-3)' }}>NAVIGATION</span>
      </div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
        {NAV_ITEMS.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.to === '/'}
            title={item.label}
            style={({ isActive }) => ({
              display: 'flex',
              alignItems: 'center',
              gap: isDesktop ? 12 : 0,
              justifyContent: isDesktop ? 'flex-start' : 'center',
              padding: isDesktop ? '10px 10px' : '10px 4px',
              borderRadius: 'var(--radius)',
              textDecoration: 'none',
              color: isActive ? 'var(--accent)' : 'var(--text-2)',
              background: isActive ? 'rgba(200,164,92,.07)' : 'transparent',
              border: isActive ? '1px solid rgba(200,164,92,.22)' : '1px solid transparent',
              fontSize: 13,
              transition: 'background .15s ease',
            })}
          >
            <span className="tnum" style={{ fontSize: 11, letterSpacing: 1.5, minWidth: isDesktop ? 20 : 'auto' }}>
              {item.number}
            </span>
            {isDesktop && <span>{item.label}</span>}
          </NavLink>
        ))}
      </div>
      {isDesktop && (
        <div
          style={{
            marginTop: 40,
            padding: '16px 10px 0',
            borderTop: '1px solid var(--line)',
            color: 'var(--text-3)',
            fontSize: 11,
            lineHeight: 1.8,
          }}
        >
          单用户本地工作区
          <br />
          凭证仅存于本地 .env
        </div>
      )}
    </nav>
  );
}

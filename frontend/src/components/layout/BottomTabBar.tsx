import { NavLink } from 'react-router-dom';
import { NAV_ITEMS } from './SideNav';

/** <768px 底部标签栏。 */
export default function BottomTabBar() {
  return (
    <nav
      aria-label="底部导航"
      style={{
        position: 'fixed',
        bottom: 0,
        left: 0,
        right: 0,
        zIndex: 40,
        display: 'flex',
        background: 'var(--surface)',
        borderTop: '1px solid var(--line)',
        paddingBottom: 'calc(env(safe-area-inset-bottom, 0px) + 6px)',
      }}
    >
      {NAV_ITEMS.map((item) => (
        <NavLink
          key={item.to}
          to={item.to}
          end={item.to === '/'}
          style={({ isActive }) => ({
            flex: 1,
            textAlign: 'center',
            padding: '10px 2px 8px',
            textDecoration: 'none',
            color: isActive ? 'var(--accent)' : 'var(--text-3)',
            borderTop: isActive ? '2px solid var(--accent)' : '2px solid transparent',
            fontSize: 10,
            lineHeight: 1.4,
          })}
        >
          <span className="tnum" style={{ display: 'block', fontSize: 10, letterSpacing: 1 }}>
            {item.number}
          </span>
          {item.label.slice(0, 4)}
        </NavLink>
      ))}
    </nav>
  );
}

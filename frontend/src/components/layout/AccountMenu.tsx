/** 顶栏账户菜单：昵称、改密、登出。 */
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button, Menu, MenuItem } from '@mui/material';
import { useAppStore } from '@/store/useAppStore';
import { useAuthStore } from '@/store/useAuthStore';
import ChangePasswordDialog from '@/components/common/ChangePasswordDialog';

export default function AccountMenu() {
  const navigate = useNavigate();
  const user = useAuthStore((state) => state.user);
  const logout = useAuthStore((state) => state.logout);
  const pushToast = useAppStore((state) => state.pushToast);
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  const [changeOpen, setChangeOpen] = useState(false);

  const doLogout = async () => {
    setAnchor(null);
    await logout();
    pushToast('已退出登录', 'info');
    navigate('/login', { replace: true });
  };

  return (
    <>
      <Button
        onClick={(event) => setAnchor(event.currentTarget)}
        aria-label="账户菜单"
        sx={{ minWidth: 44, minHeight: 44, color: 'var(--text-2)', textTransform: 'none', fontSize: 12 }}
      >
        {user?.displayName ?? '账户'} ▾
      </Button>
      <Menu
        anchorEl={anchor}
        open={Boolean(anchor)}
        onClose={() => setAnchor(null)}
        PaperProps={{ style: { background: 'var(--surface)', border: '1px solid var(--line)' } }}
      >
        <MenuItem disabled style={{ fontSize: 12, color: 'var(--text-3)' }}>
          {user?.email ?? ''}
        </MenuItem>
        <MenuItem
          onClick={() => {
            setAnchor(null);
            setChangeOpen(true);
          }}
          style={{ fontSize: 13, minHeight: 44 }}
        >
          修改密码
        </MenuItem>
        <MenuItem onClick={() => void doLogout()} style={{ fontSize: 13, minHeight: 44 }}>
          退出登录
        </MenuItem>
      </Menu>
      <ChangePasswordDialog open={changeOpen} onClose={() => setChangeOpen(false)} />
    </>
  );
}

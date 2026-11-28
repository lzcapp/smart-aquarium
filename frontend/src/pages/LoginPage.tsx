/** 登录页：居中单栏、衬线标题、细线边框、暖金主按钮；移动端全宽卡片。 */
import { useState, type FormEvent } from 'react';
import { Button, TextField } from '@mui/material';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useAppStore } from '@/store/useAppStore';
import { useAuthStore } from '@/store/useAuthStore';

interface LocationState {
  from?: string;
}

export default function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const login = useAuthStore((state) => state.login);
  const pushToast = useAppStore((state) => state.pushToast);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const from = (location.state as LocationState | null)?.from ?? '/';

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setSubmitting(true);
    try {
      const user = await login({ email: email.trim(), password });
      pushToast(`欢迎回来，${user.displayName}`, 'success');
      navigate(from, { replace: true });
    } catch (reason) {
      pushToast(reason instanceof Error ? reason.message : '登录失败', 'error');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      style={{
        minHeight: '100dvh',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: 20,
        background: 'var(--bg)',
      }}
    >
      <form
        onSubmit={(event) => void submit(event)}
        style={{
          width: '100%',
          maxWidth: 420,
          padding: 32,
          background: 'var(--surface)',
          border: '1px solid var(--line)',
          borderRadius: 'var(--radius)',
        }}
      >
        <div style={{ fontFamily: 'var(--serif)', fontSize: 26, letterSpacing: 2, marginBottom: 6 }}>
          智慧鱼缸
        </div>
        <div style={{ color: 'var(--text-3)', fontSize: 12, marginBottom: 32, letterSpacing: 1 }}>
          SMART AQUARIUM · 登录工作区
        </div>

        <TextField
          fullWidth
          label="邮箱"
          type="email"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          margin="normal"
          required
          inputProps={{ style: { fontSize: 16 } }}
        />
        <TextField
          fullWidth
          label="密码"
          type="password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          margin="normal"
          required
          inputProps={{ style: { fontSize: 16 } }}
        />

        <Button
          type="submit"
          fullWidth
          variant="contained"
          disabled={submitting}
          sx={{ mt: 3, minHeight: 44, background: 'var(--accent)', color: '#1a150d', fontWeight: 600 }}
        >
          {submitting ? '登录中…' : '登录'}
        </Button>

        <div style={{ marginTop: 20, textAlign: 'center', color: 'var(--text-3)', fontSize: 13 }}>
          还没有账户？{' '}
          <Link to="/register" style={{ color: 'var(--accent)', textDecoration: 'none' }}>
            注册新账户
          </Link>
        </div>
      </form>
    </div>
  );
}

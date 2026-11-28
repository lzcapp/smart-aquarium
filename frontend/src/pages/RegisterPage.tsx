/** 注册页：邮箱/昵称/密码；首个注册者自动成为 bootstrap 账户。 */
import { useState, type FormEvent } from 'react';
import { Button, TextField } from '@mui/material';
import { Link, useNavigate } from 'react-router-dom';
import { useAppStore } from '@/store/useAppStore';
import { useAuthStore } from '@/store/useAuthStore';

export default function RegisterPage() {
  const navigate = useNavigate();
  const register = useAuthStore((state) => state.register);
  const pushToast = useAppStore((state) => state.pushToast);
  const [email, setEmail] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setSubmitting(true);
    try {
      const user = await register({ email: email.trim(), displayName: displayName.trim(), password });
      pushToast(user.isBootstrap ? '已创建首个账户，欢迎使用' : '注册成功，欢迎使用', 'success');
      navigate('/', { replace: true });
    } catch (reason) {
      pushToast(reason instanceof Error ? reason.message : '注册失败', 'error');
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
          创建账户
        </div>
        <div style={{ color: 'var(--text-3)', fontSize: 12, marginBottom: 28, letterSpacing: 1 }}>
          SMART AQUARIUM · 数据按账户隔离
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
          label="昵称"
          value={displayName}
          onChange={(event) => setDisplayName(event.target.value)}
          margin="normal"
          required
          inputProps={{ style: { fontSize: 16 } }}
        />
        <TextField
          fullWidth
          label="密码（至少 8 位，含字母与数字）"
          type="password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          margin="normal"
          required
          inputProps={{ minLength: 8, style: { fontSize: 16 } }}
        />

        <Button
          type="submit"
          fullWidth
          variant="contained"
          disabled={submitting}
          sx={{ mt: 3, minHeight: 44, background: 'var(--accent)', color: '#1a150d', fontWeight: 600 }}
        >
          {submitting ? '注册中…' : '注册'}
        </Button>

        <div style={{ marginTop: 20, textAlign: 'center', color: 'var(--text-3)', fontSize: 13 }}>
          已有账户？{' '}
          <Link to="/login" style={{ color: 'var(--accent)', textDecoration: 'none' }}>
            前往登录
          </Link>
        </div>
      </form>
    </div>
  );
}

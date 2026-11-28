/** 修改密码弹窗；移动端全屏抽屉式。 */
import { useState, type FormEvent } from 'react';
import { Button, Dialog, TextField } from '@mui/material';
import { useMediaQuery } from '@/hooks/useMediaQuery';
import { useAppStore } from '@/store/useAppStore';
import { useAuthStore } from '@/store/useAuthStore';

interface ChangePasswordDialogProps {
  open: boolean;
  onClose: () => void;
}

export default function ChangePasswordDialog({ open, onClose }: ChangePasswordDialogProps) {
  const { isMobile } = useMediaQuery();
  const changePassword = useAuthStore((state) => state.changePassword);
  const pushToast = useAppStore((state) => state.pushToast);
  const [oldPassword, setOldPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setSubmitting(true);
    try {
      await changePassword({ oldPassword, newPassword });
      pushToast('密码已更新', 'success');
      setOldPassword('');
      setNewPassword('');
      onClose();
    } catch (reason) {
      pushToast(reason instanceof Error ? reason.message : '修改失败', 'error');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Dialog
      open={open}
      onClose={onClose}
      fullWidth
      fullScreen={isMobile}
      maxWidth="xs"
      PaperProps={{ style: { background: 'var(--surface)', border: '1px solid var(--line)' } }}
    >
      <form onSubmit={(event) => void submit(event)} style={{ padding: 24 }}>
        <div style={{ fontFamily: 'var(--serif)', fontSize: 20, marginBottom: 20 }}>修改密码</div>
        <TextField
          fullWidth
          label="原密码"
          type="password"
          value={oldPassword}
          onChange={(event) => setOldPassword(event.target.value)}
          margin="normal"
          required
          inputProps={{ style: { fontSize: 16 } }}
        />
        <TextField
          fullWidth
          label="新密码（至少 8 位，含字母与数字）"
          type="password"
          value={newPassword}
          onChange={(event) => setNewPassword(event.target.value)}
          margin="normal"
          required
          inputProps={{ minLength: 8, style: { fontSize: 16 } }}
        />
        <div style={{ display: 'flex', gap: 10, marginTop: 24, justifyContent: 'flex-end' }}>
          <Button onClick={onClose} sx={{ minHeight: 44, color: 'var(--text-2)' }}>
            取消
          </Button>
          <Button
            type="submit"
            variant="contained"
            disabled={submitting}
            sx={{ minHeight: 44, minWidth: 88, background: 'var(--accent)', color: '#1a150d' }}
          >
            {submitting ? '保存中…' : '保存'}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

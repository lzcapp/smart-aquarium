import { Alert, Snackbar } from '@mui/material';
import { useAppStore } from '@/store/useAppStore';

/** 全局 toast 容器。 */
export default function Toast() {
  const toasts = useAppStore((state) => state.toasts);
  const dismiss = useAppStore((state) => state.dismissToast);
  const current = toasts[0];

  return (
    <Snackbar
      open={Boolean(current)}
      autoHideDuration={4200}
      onClose={() => current && dismiss(current.id)}
      anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}
    >
      {current ? (
        <Alert
          severity={current.severity === 'error' ? 'error' : current.severity === 'success' ? 'success' : 'info'}
          variant="outlined"
          onClose={() => dismiss(current.id)}
          sx={{ background: 'var(--surface-2)', color: 'var(--text)' }}
        >
          {current.message}
        </Alert>
      ) : undefined}
    </Snackbar>
  );
}

import { useEffect, useState } from 'react';
import { useMediaQuery } from '@/hooks/useMediaQuery';
import { Button, Drawer, MenuItem, TextField } from '@mui/material';
import type { MaintenanceInput, MaintenanceTask, MaintenanceType } from '@/types/maintenance';
import { MAINTENANCE_LABEL } from '@/types/maintenance';
import { shiftDay, today } from '@/utils/date';

interface MaintenanceFormDialogProps {
  open: boolean;
  initial: MaintenanceTask | null;
  onClose: () => void;
  onSubmit: (data: MaintenanceInput) => Promise<void>;
}

const TYPES = Object.keys(MAINTENANCE_LABEL) as MaintenanceType[];

/** 维护任务新增 / 编辑表单：移动端底部抽屉，桌面侧抽屉（与类型化事件表单一致）。 */
export default function MaintenanceFormDialog({
  open,
  initial,
  onClose,
  onSubmit,
}: MaintenanceFormDialogProps) {
  const [title, setTitle] = useState('');
  const [type, setType] = useState<MaintenanceType>('OTHER');
  const [intervalDays, setIntervalDays] = useState('7');
  const [lastDoneOn, setLastDoneOn] = useState('');
  const [nextDueOn, setNextDueOn] = useState(today());
  const [note, setNote] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const { isMobile } = useMediaQuery();

  useEffect(() => {
    if (!open) return;
    setTitle(initial?.title ?? '');
    setType(initial?.type ?? 'OTHER');
    setIntervalDays(String(initial?.intervalDays ?? 7));
    setLastDoneOn(initial?.lastDoneOn ?? '');
    setNextDueOn(initial?.nextDueOn ?? today());
    setNote(initial?.note ?? '');
  }, [open, initial]);

  const handleIntervalChange = (value: string) => {
    setIntervalDays(value);
    if (!initial && lastDoneOn) {
      setNextDueOn(shiftDay(lastDoneOn, Number(value) || 1));
    }
  };

  const handleSubmit = async () => {
    if (!title.trim()) return;
    setSubmitting(true);
    try {
      await onSubmit({
        title: title.trim(),
        type,
        intervalDays: Math.max(1, Number(intervalDays) || 1),
        lastDoneOn: lastDoneOn || null,
        nextDueOn,
        note: note.trim() || null,
      });
    } finally {
      setSubmitting(false);
    }
  };

  const inputStyle = { fontSize: 16 };

  return (
    <Drawer
      anchor={isMobile ? 'bottom' : 'right'}
      open={open}
      onClose={onClose}
      PaperProps={{
        style: {
          background: 'var(--surface)',
          border: '1px solid var(--line)',
          width: isMobile ? '100%' : 420,
          maxHeight: isMobile ? '92dvh' : '100vh',
          padding: 20,
          overflowY: 'auto',
        },
      }}
    >
      <div style={{ fontFamily: 'var(--serif)', fontSize: 22, marginBottom: 18 }}>
        {initial ? '编辑维护任务' : '新增维护任务'}
      </div>

      <TextField
        label="任务名称"
        value={title}
        onChange={(event) => setTitle(event.target.value)}
        fullWidth
        margin="normal"
        inputProps={inputStyle}
      />
      <TextField
        label="类型"
        select
        value={type}
        onChange={(event) => setType(event.target.value as MaintenanceType)}
        fullWidth
        margin="normal"
        inputProps={inputStyle}
      >
        {TYPES.map((item) => (
          <MenuItem key={item} value={item}>
            {MAINTENANCE_LABEL[item]}
          </MenuItem>
        ))}
      </TextField>
      <TextField
        label="周期（天）"
        type="number"
        value={intervalDays}
        onChange={(event) => handleIntervalChange(event.target.value)}
        inputProps={{ ...inputStyle, min: 1, inputMode: 'numeric' as const }}
        fullWidth
        margin="normal"
      />
      <TextField
        label="上次执行"
        type="date"
        value={lastDoneOn}
        onChange={(event) => setLastDoneOn(event.target.value)}
        InputLabelProps={{ shrink: true }}
        fullWidth
        margin="normal"
        inputProps={inputStyle}
      />
      <TextField
        label="下次到期"
        type="date"
        value={nextDueOn}
        onChange={(event) => setNextDueOn(event.target.value)}
        InputLabelProps={{ shrink: true }}
        fullWidth
        margin="normal"
        inputProps={inputStyle}
      />
      <TextField
        label="备注"
        value={note}
        onChange={(event) => setNote(event.target.value)}
        multiline
        minRows={2}
        fullWidth
        margin="normal"
        inputProps={inputStyle}
      />

      <div style={{ display: 'flex', gap: 10, justifyContent: 'flex-end', marginTop: 20 }}>
        <Button onClick={onClose} sx={{ minHeight: 44, color: 'var(--text-2)' }}>
          取消
        </Button>
        <Button
          variant="contained"
          onClick={() => void handleSubmit()}
          disabled={submitting || !title.trim()}
          sx={{ minHeight: 44, minWidth: 88, background: 'var(--accent)', color: '#1a150d' }}
        >
          {submitting ? '保存中…' : '保存'}
        </Button>
      </div>
    </Drawer>
  );
}

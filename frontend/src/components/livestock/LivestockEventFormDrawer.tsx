/** 加鱼事件表单抽屉：品种/数量/体长cm/单价/日期/原因；移动端底部抽屉、数字键盘。 */
import { useEffect, useState } from 'react';
import { Button, Drawer, MenuItem, TextField } from '@mui/material';
import { useMediaQuery } from '@/hooks/useMediaQuery';
import livestockEventsApi from '@/api/livestockEvents';
import { useAppStore } from '@/store/useAppStore';
import { LIVESTOCK_EVENT_LABEL, type CreatureCategory, type LivestockEventType } from '@/types/livestockEvent';
import { today } from '@/utils/date';

interface LivestockEventFormDrawerProps {
  open: boolean;
  onClose: () => void;
  onSaved: () => void;
}

const EVENT_TYPES: LivestockEventType[] = ['ADD', 'REMOVE', 'DEATH', 'TRANSFER', 'SICK', 'RECOVER'];
const CATEGORIES: Array<{ value: CreatureCategory; label: string }> = [
  { value: 'FISH', label: '鱼' },
  { value: 'PLANT', label: '水草' },
  { value: 'SHRIMP', label: '虾' },
  { value: 'SNAIL', label: '螺' },
  { value: 'OTHER', label: '其他' },
];

function genId(): string {
  return typeof crypto !== 'undefined' && 'randomUUID' in crypto
    ? crypto.randomUUID()
    : `evt-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

export default function LivestockEventFormDrawer({ open, onClose, onSaved }: LivestockEventFormDrawerProps) {
  const { isMobile } = useMediaQuery();
  const pushToast = useAppStore((state) => state.pushToast);
  const [eventType, setEventType] = useState<LivestockEventType>('ADD');
  const [speciesName, setSpeciesName] = useState('');
  const [category, setCategory] = useState<CreatureCategory>('FISH');
  const [count, setCount] = useState('1');
  const [sizeCm, setSizeCm] = useState('');
  const [unitPrice, setUnitPrice] = useState('');
  const [eventDate, setEventDate] = useState(today());
  const [reason, setReason] = useState('');
  const [note, setNote] = useState('');
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (open) {
      setEventType('ADD');
      setSpeciesName('');
      setCategory('FISH');
      setCount('1');
      setSizeCm('');
      setUnitPrice('');
      setEventDate(today());
      setReason('');
      setNote('');
    }
  }, [open]);

  const submit = async () => {
    if (!speciesName.trim()) {
      pushToast('请填写品种名称', 'error');
      return;
    }
    setSubmitting(true);
    try {
      await livestockEventsApi.create({
        clientRequestId: genId(),
        eventType,
        speciesName: speciesName.trim(),
        category,
        count: Math.max(1, Number(count) || 1),
        sizeCm: sizeCm ? Number(sizeCm) : null,
        unitPrice: unitPrice ? Number(unitPrice) : null,
        eventDate,
        reason: reason.trim() || null,
        note: note.trim() || null,
      });
      pushToast('已记录', 'success');
      onSaved();
      onClose();
    } catch (reason2) {
      pushToast(reason2 instanceof Error ? reason2.message : '记录失败', 'error');
    } finally {
      setSubmitting(false);
    }
  };

  const inputProps = { style: { fontSize: 16 } };

  return (
    <Drawer
      anchor={isMobile ? 'bottom' : 'right'}
      open={open}
      onClose={onClose}
      PaperProps={{
        style: {
          background: 'var(--surface)',
          border: '1px solid var(--line)',
          width: isMobile ? '100%' : 400,
          maxHeight: isMobile ? '92dvh' : '100vh',
          padding: 20,
          overflowY: 'auto',
        },
      }}
    >
      <div style={{ fontFamily: 'var(--serif)', fontSize: 22, marginBottom: 18 }}>生物事件</div>

      <TextField fullWidth select label="事件类型" value={eventType} onChange={(e) => setEventType(e.target.value as LivestockEventType)} margin="normal" inputProps={inputProps}>
        {EVENT_TYPES.map((item) => (
          <MenuItem key={item} value={item}>{LIVESTOCK_EVENT_LABEL[item]}</MenuItem>
        ))}
      </TextField>

      <TextField fullWidth label="品种名称" value={speciesName} onChange={(e) => setSpeciesName(e.target.value)} margin="normal" inputProps={inputProps} />

      <div style={{ display: 'flex', gap: 12 }}>
        <TextField select label="分类" value={category} onChange={(e) => setCategory(e.target.value as CreatureCategory)} margin="normal" style={{ flex: 1 }} inputProps={inputProps}>
          {CATEGORIES.map((item) => (
            <MenuItem key={item.value} value={item.value}>{item.label}</MenuItem>
          ))}
        </TextField>
        <TextField label="数量" type="number" value={count} onChange={(e) => setCount(e.target.value)} margin="normal" style={{ width: 110 }} inputProps={{ ...inputProps, min: 1, inputMode: 'numeric' as const }} />
      </div>

      <div style={{ display: 'flex', gap: 12 }}>
        <TextField label="体长" type="number" value={sizeCm} onChange={(e) => setSizeCm(e.target.value)} margin="normal" style={{ flex: 1 }} InputProps={{ endAdornment: <span style={{ color: 'var(--text-3)', fontSize: 12 }}>cm</span> }} inputProps={{ ...inputProps, min: 0, step: 0.1, inputMode: 'decimal' as const }} />
        <TextField label="单价" type="number" value={unitPrice} onChange={(e) => setUnitPrice(e.target.value)} margin="normal" style={{ flex: 1 }} InputProps={{ endAdornment: <span style={{ color: 'var(--text-3)', fontSize: 12 }}>元</span> }} inputProps={{ ...inputProps, min: 0, step: 0.1, inputMode: 'decimal' as const }} />
      </div>

      <TextField fullWidth label="日期" type="date" value={eventDate} onChange={(e) => setEventDate(e.target.value)} margin="normal" InputLabelProps={{ shrink: true }} inputProps={inputProps} />
      <TextField fullWidth label="原因/去向" value={reason} onChange={(e) => setReason(e.target.value)} margin="normal" inputProps={inputProps} />
      <TextField fullWidth label="备注" value={note} onChange={(e) => setNote(e.target.value)} margin="normal" multiline minRows={2} inputProps={inputProps} />

      <div style={{ display: 'flex', gap: 10, justifyContent: 'flex-end', marginTop: 20 }}>
        <Button onClick={onClose} sx={{ minHeight: 44, color: 'var(--text-2)' }}>取消</Button>
        <Button variant="contained" onClick={() => void submit()} disabled={submitting} sx={{ minHeight: 44, minWidth: 88, background: 'var(--accent)', color: '#1a150d' }}>
          {submitting ? '记录中…' : '记录'}
        </Button>
      </div>
    </Drawer>
  );
}

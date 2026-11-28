import { useEffect, useState } from 'react';
import { useMediaQuery } from '@/hooks/useMediaQuery';
import {
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControlLabel,
  MenuItem,
  Switch,
  TextField,
} from '@mui/material';
import type { Creature, CreatureCategory, CreatureInput, CreatureStatus } from '@/types/creature';
import { CATEGORY_LABEL, STATUS_LABEL } from '@/types/creature';
import { today } from '@/utils/date';

interface CreatureFormDialogProps {
  open: boolean;
  initial: Creature | null;
  defaultCategory?: CreatureCategory;
  onClose: () => void;
  onSubmit: (data: CreatureInput) => Promise<void>;
}

const CATEGORIES = Object.keys(CATEGORY_LABEL) as CreatureCategory[];
const STATUSES = Object.keys(STATUS_LABEL) as CreatureStatus[];

/** 生物新增 / 编辑表单弹窗。 */
export default function CreatureFormDialog({
  open,
  initial,
  defaultCategory = 'FISH',
  onClose,
  onSubmit,
}: CreatureFormDialogProps) {
  const [name, setName] = useState('');
  const [category, setCategory] = useState<CreatureCategory>(defaultCategory);
  const [count, setCount] = useState('1');
  const [addedOn, setAddedOn] = useState(today());
  const [status, setStatus] = useState<CreatureStatus>('ACTIVE');
  const [note, setNote] = useState('');
  const [unitPrice, setUnitPrice] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const { isMobile } = useMediaQuery();

  useEffect(() => {
    if (!open) return;
    setName(initial?.name ?? '');
    setCategory(initial?.category ?? defaultCategory);
    setCount(String(initial?.count ?? 1));
    setAddedOn(initial?.addedOn ?? today());
    setStatus(initial?.status ?? 'ACTIVE');
    setNote(initial?.note ?? '');
    setUnitPrice(initial?.unitPrice === null || initial?.unitPrice === undefined ? '' : String(initial.unitPrice));
  }, [open, initial, defaultCategory]);

  const handleSubmit = async () => {
    if (!name.trim()) return;
    setSubmitting(true);
    try {
      await onSubmit({
        name: name.trim(),
        category,
        count: Math.max(0, Number(count) || 0),
        addedOn,
        status,
        note: note.trim() || null,
        unitPrice: unitPrice.trim() ? Number(unitPrice) : null,
      });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Dialog open={open} onClose={onClose} maxWidth="sm" fullWidth fullScreen={isMobile}>
      <DialogTitle>{initial ? '编辑生物档案' : '新增生物档案'}</DialogTitle>
      <DialogContent>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14, marginTop: 8 }}>
          <TextField label="品种名称" value={name} onChange={(event) => setName(event.target.value)} fullWidth />
          <TextField
            label="分类"
            select
            value={category}
            onChange={(event) => setCategory(event.target.value as CreatureCategory)}
            fullWidth
          >
            {CATEGORIES.map((item) => (
              <MenuItem key={item} value={item}>
                {CATEGORY_LABEL[item]}
              </MenuItem>
            ))}
          </TextField>
          <TextField
            label="数量"
            type="number"
            value={count}
            onChange={(event) => setCount(event.target.value)}
            inputProps={{ min: 0 }}
            fullWidth
          />
          <TextField
            label="入缸日期"
            type="date"
            value={addedOn}
            onChange={(event) => setAddedOn(event.target.value)}
            InputLabelProps={{ shrink: true }}
            fullWidth
          />
          <TextField
            label="状态"
            select
            value={status}
            onChange={(event) => setStatus(event.target.value as CreatureStatus)}
            fullWidth
          >
            {STATUSES.map((item) => (
              <MenuItem key={item} value={item}>
                {STATUS_LABEL[item]}
              </MenuItem>
            ))}
          </TextField>
          <TextField
            label="单价（可选）"
            type="number"
            value={unitPrice}
            onChange={(event) => setUnitPrice(event.target.value)}
            inputProps={{ min: 0, step: '0.01' }}
            fullWidth
          />
          <TextField
            label="备注"
            value={note}
            onChange={(event) => setNote(event.target.value)}
            multiline
            minRows={2}
            fullWidth
            style={{ gridColumn: '1 / -1' }}
          />
          <FormControlLabel
            control={<Switch checked={status === 'ACTIVE'} onChange={() => setStatus(status === 'ACTIVE' ? 'SICK' : 'ACTIVE')} />}
            label="状态正常"
            style={{ gridColumn: '1 / -1' }}
          />
        </div>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>取消</Button>
        <Button variant="contained" onClick={() => void handleSubmit()} disabled={submitting || !name.trim()}>
          {submitting ? '保存中…' : '保存'}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

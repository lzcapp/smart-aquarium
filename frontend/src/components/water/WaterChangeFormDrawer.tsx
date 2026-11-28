/** 换水表单抽屉：升数/水类型/水温/除氯+产品/添加剂动态行/实时换水比例。 */
import { useEffect, useState } from 'react';
import { Button, Drawer, MenuItem, Switch as MuiSwitch, TextField } from '@mui/material';
import { useMediaQuery } from '@/hooks/useMediaQuery';
import waterChangesApi from '@/api/waterChanges';
import { useAppStore } from '@/store/useAppStore';
import { WATER_EVENT_LABEL, WATER_TYPE_LABEL, type WaterEventType, type WaterType } from '@/types/waterChange';

interface WaterChangeFormDrawerProps {
  open: boolean;
  onClose: () => void;
  onSaved: () => void;
  tankVolumeL: number;
}

interface AdditiveRow {
  name: string;
  dose: string;
  unit: string;
}

const WATER_TYPES = Object.keys(WATER_TYPE_LABEL) as WaterType[];
const EVENT_TYPES = Object.keys(WATER_EVENT_LABEL) as WaterEventType[];

function genId(): string {
  return typeof crypto !== 'undefined' && 'randomUUID' in crypto
    ? crypto.randomUUID()
    : `water-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

export default function WaterChangeFormDrawer({ open, onClose, onSaved, tankVolumeL }: WaterChangeFormDrawerProps) {
  const { isMobile } = useMediaQuery();
  const pushToast = useAppStore((state) => state.pushToast);
  const [eventType, setEventType] = useState<WaterEventType>('CHANGE');
  const [volumeL, setVolumeL] = useState('');
  const [waterType, setWaterType] = useState<WaterType>('RO');
  const [waterTempC, setWaterTempC] = useState('');
  const [dechlorinated, setDechlorinated] = useState(true);
  const [product, setProduct] = useState('');
  const [phAfter, setPhAfter] = useState('');
  const [tdsAfter, setTdsAfter] = useState('');
  const [note, setNote] = useState('');
  const [additives, setAdditives] = useState<AdditiveRow[]>([]);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (open) {
      setEventType('CHANGE');
      setVolumeL('');
      setWaterType('RO');
      setWaterTempC('');
      setDechlorinated(true);
      setProduct('');
      setPhAfter('');
      setTdsAfter('');
      setNote('');
      setAdditives([]);
    }
  }, [open]);

  const volumeNum = Number(volumeL) || 0;
  const ratio = tankVolumeL > 0 ? volumeNum / tankVolumeL : 0;
  const ratioPct = Math.round(ratio * 100);

  const submit = async () => {
    if (volumeNum <= 0) {
      pushToast('请填写有效水量', 'error');
      return;
    }
    const confirmLarge = ratio > 2;
    if (confirmLarge) {
      const ok = window.confirm(`换水量 ${volumeNum}L 超过缸容 ${tankVolumeL}L 的 2 倍（${ratioPct}%），确认继续？`);
      if (!ok) return;
    }
    setSubmitting(true);
    try {
      const result = await waterChangesApi.create({
        clientRequestId: genId(),
        eventType,
        volumeL: volumeNum,
        waterType,
        waterTempC: waterTempC ? Number(waterTempC) : null,
        dechlorinated,
        dechlorinatorProduct: dechlorinated && product.trim() ? product.trim() : null,
        phAfter: phAfter ? Number(phAfter) : null,
        tdsAfter: tdsAfter ? Number(tdsAfter) : null,
        note: note.trim() || null,
        additives: additives
          .filter((row) => row.name.trim())
          .map((row) => ({ name: row.name.trim(), dose: Number(row.dose) || 0, unit: row.unit || 'ml' })),
        confirmLargeVolume: confirmLarge,
      });
      if (result.warning) {
        pushToast(result.warning, 'info');
      }
      pushToast('换水已记录', 'success');
      onSaved();
      onClose();
    } catch (reason) {
      pushToast(reason instanceof Error ? reason.message : '记录失败', 'error');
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
          width: isMobile ? '100%' : 420,
          maxHeight: isMobile ? '92dvh' : '100vh',
          padding: 20,
          overflowY: 'auto',
        },
      }}
    >
      <div style={{ fontFamily: 'var(--serif)', fontSize: 22, marginBottom: 18 }}>换水记录</div>

      <TextField fullWidth select label="类型" value={eventType} onChange={(e) => setEventType(e.target.value as WaterEventType)} margin="normal" inputProps={inputProps}>
        {EVENT_TYPES.map((item) => (
          <MenuItem key={item} value={item}>{WATER_EVENT_LABEL[item]}</MenuItem>
        ))}
      </TextField>

      <TextField
        fullWidth
        label="水量"
        type="number"
        value={volumeL}
        onChange={(e) => setVolumeL(e.target.value)}
        margin="normal"
        InputProps={{ endAdornment: <span style={{ color: 'var(--text-3)', fontSize: 12 }}>L</span> }}
        inputProps={{ ...inputProps, min: 0, step: 0.5, inputMode: 'decimal' as const }}
      />

      {/* 实时换水比例条：>100% 用 warn，>200% 二次确认 */}
      <div style={{ margin: '8px 0 14px' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 11, marginBottom: 6 }}>
          <span style={{ color: 'var(--text-3)' }}>换水比例</span>
          <span className="tnum" style={{ color: ratioPct > 100 ? 'var(--warn)' : 'var(--text-2)' }}>
            {volumeNum ? `${ratioPct}%` : '—'} / 缸容 {tankVolumeL}L
          </span>
        </div>
        <div style={{ height: 5, background: 'var(--surface-2)', borderRadius: 3, overflow: 'hidden' }}>
          <div style={{ width: `${Math.min(100, ratioPct)}%`, height: '100%', background: ratioPct > 100 ? 'var(--warn)' : 'var(--accent)' }} />
        </div>
      </div>

      <TextField fullWidth select label="水源类型" value={waterType} onChange={(e) => setWaterType(e.target.value as WaterType)} margin="normal" inputProps={inputProps}>
        {WATER_TYPES.map((item) => (
          <MenuItem key={item} value={item}>{WATER_TYPE_LABEL[item]}</MenuItem>
        ))}
      </TextField>

      <TextField fullWidth label="水温" type="number" value={waterTempC} onChange={(e) => setWaterTempC(e.target.value)} margin="normal" InputProps={{ endAdornment: <span style={{ color: 'var(--text-3)', fontSize: 12 }}>°C</span> }} inputProps={{ ...inputProps, min: 0, max: 45, inputMode: 'decimal' as const }} />

      <div style={{ display: 'flex', alignItems: 'center', gap: 10, margin: '14px 0' }}>
        <MuiSwitch checked={dechlorinated} onChange={(e) => setDechlorinated(e.target.checked)} />
        <span style={{ fontSize: 14, color: 'var(--text-2)' }}>已除氯</span>
      </div>

      {dechlorinated && (
        <TextField fullWidth label="除氯剂产品" value={product} onChange={(e) => setProduct(e.target.value)} margin="normal" inputProps={inputProps} />
      )}

      <div style={{ display: 'flex', gap: 12 }}>
        <TextField label="换水后 pH" type="number" value={phAfter} onChange={(e) => setPhAfter(e.target.value)} margin="normal" style={{ flex: 1 }} inputProps={{ ...inputProps, min: 0, max: 14, step: 0.1, inputMode: 'decimal' as const }} />
        <TextField label="换水后 TDS" type="number" value={tdsAfter} onChange={(e) => setTdsAfter(e.target.value)} margin="normal" style={{ flex: 1 }} inputProps={{ ...inputProps, min: 0, inputMode: 'numeric' as const }} />
      </div>

      {/* 添加剂动态行 */}
      <div style={{ marginTop: 12 }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <span style={{ fontSize: 12, color: 'var(--text-2)' }}>添加剂</span>
          <Button size="small" onClick={() => setAdditives((rows) => [...rows, { name: '', dose: '', unit: 'ml' }])} sx={{ minHeight: 44, color: 'var(--accent)' }}>
            + 添加
          </Button>
        </div>
        {additives.map((row, index) => (
          <div key={index} style={{ display: 'flex', gap: 8, marginTop: 8, alignItems: 'center' }}>
            <TextField size="small" label="名称" value={row.name} onChange={(e) => setAdditives((rows) => rows.map((r, i) => (i === index ? { ...r, name: e.target.value } : r)))} style={{ flex: 2 }} inputProps={inputProps} />
            <TextField size="small" label="剂量" type="number" value={row.dose} onChange={(e) => setAdditives((rows) => rows.map((r, i) => (i === index ? { ...r, dose: e.target.value } : r)))} style={{ flex: 1 }} inputProps={{ ...inputProps, min: 0, inputMode: 'decimal' as const }} />
            <Button size="small" onClick={() => setAdditives((rows) => rows.filter((_, i) => i !== index))} sx={{ minHeight: 44, color: 'var(--danger)' }}>×</Button>
          </div>
        ))}
      </div>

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

/** 缸体设置卡：缸容/建缸日/目标水质带。 */
import { useState } from 'react';
import { Button, TextField } from '@mui/material';
import tanksApi from '@/api/tanks';
import { useAppStore } from '@/store/useAppStore';
import type { Tank } from '@/types/tank';

interface TankSettingsCardProps {
  tank: Tank;
  onSaved: () => void;
}

export default function TankSettingsCard({ tank, onSaved }: TankSettingsCardProps) {
  const pushToast = useAppStore((state) => state.pushToast);
  const [editing, setEditing] = useState(false);
  const [volume, setVolume] = useState(String(tank.totalVolumeL));
  const [tempMin, setTempMin] = useState(String(tank.targetTempMin));
  const [tempMax, setTempMax] = useState(String(tank.targetTempMax));
  const [phMin, setPhMin] = useState(String(tank.targetPhMin));
  const [phMax, setPhMax] = useState(String(tank.targetPhMax));
  const [saving, setSaving] = useState(false);

  const save = async () => {
    setSaving(true);
    try {
      await tanksApi.update(tank.id, {
        totalVolumeL: Number(volume) || tank.totalVolumeL,
        targetTempMin: Number(tempMin),
        targetTempMax: Number(tempMax),
        targetPhMin: Number(phMin),
        targetPhMax: Number(phMax),
      });
      pushToast('缸体设置已保存', 'success');
      setEditing(false);
      onSaved();
    } catch (reason) {
      pushToast(reason instanceof Error ? reason.message : '保存失败', 'error');
    } finally {
      setSaving(false);
    }
  };

  const rowStyle = { display: 'flex', justifyContent: 'space-between', fontSize: 13, padding: '6px 0' } as const;

  if (!editing) {
    return (
      <div>
        <div style={rowStyle}><span style={{ color: 'var(--text-3)' }}>缸容</span><span className="tnum">{tank.totalVolumeL} L</span></div>
        <div style={rowStyle}><span style={{ color: 'var(--text-3)' }}>建缸日</span><span className="tnum">{tank.setupOn ?? '—'}</span></div>
        <div style={rowStyle}><span style={{ color: 'var(--text-3)' }}>目标温度</span><span className="tnum">{tank.targetTempMin}–{tank.targetTempMax} °C</span></div>
        <div style={rowStyle}><span style={{ color: 'var(--text-3)' }}>目标 pH</span><span className="tnum">{tank.targetPhMin}–{tank.targetPhMax}</span></div>
        <div style={rowStyle}><span style={{ color: 'var(--text-3)' }}>目标 TDS</span><span className="tnum">{tank.targetTdsMin}–{tank.targetTdsMax} ppm</span></div>
        <Button size="small" onClick={() => setEditing(true)} sx={{ mt: 1, minHeight: 44, color: "var(--accent)" }}>
          编辑缸体设置
        </Button>
      </div>
    );
  }

  const inputProps = { style: { fontSize: 16 } };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
      <TextField size="small" label="缸容" type="number" value={volume} onChange={(e) => setVolume(e.target.value)} InputProps={{ endAdornment: <span style={{ color: 'var(--text-3)', fontSize: 12 }}>L</span> }} inputProps={{ ...inputProps, min: 1 }} />
      <div style={{ display: 'flex', gap: 10 }}>
        <TextField size="small" label="温度下限" type="number" value={tempMin} onChange={(e) => setTempMin(e.target.value)} inputProps={{ ...inputProps, step: 0.5 }} />
        <TextField size="small" label="温度上限" type="number" value={tempMax} onChange={(e) => setTempMax(e.target.value)} inputProps={{ ...inputProps, step: 0.5 }} />
      </div>
      <div style={{ display: 'flex', gap: 10 }}>
        <TextField size="small" label="pH 下限" type="number" value={phMin} onChange={(e) => setPhMin(e.target.value)} inputProps={{ ...inputProps, step: 0.1 }} />
        <TextField size="small" label="pH 上限" type="number" value={phMax} onChange={(e) => setPhMax(e.target.value)} inputProps={{ ...inputProps, step: 0.1 }} />
      </div>
      <div style={{ display: 'flex', gap: 10, justifyContent: 'flex-end' }}>
        <Button onClick={() => setEditing(false)} sx={{ minHeight: 44, color: 'var(--text-2)' }}>取消</Button>
        <Button variant="contained" onClick={() => void save()} disabled={saving} sx={{ minHeight: 44, background: 'var(--accent)', color: '#1a150d' }}>
          {saving ? '保存中…' : '保存'}
        </Button>
      </div>
    </div>
  );
}

import { useEffect, useState } from 'react';
import { Button, MenuItem, TextField } from '@mui/material';
import AddIcon from '@mui/icons-material/Add';
import { metricBindingsApi } from '@/api/metricBindings';
import { useAppStore } from '@/store/useAppStore';
import { useMetricStore } from '@/store/useMetricStore';
import type { MetricBindingInput } from '@/types/metric';
import BindingOptionSelect, { type BindingSelection } from './BindingOptionSelect';

/** 指标绑定区块：级联选择、表单、列表、冲突提示与恢复默认。 */
export default function MetricBindingEditor() {
  const pushToast = useAppStore((state) => state.pushToast);
  const dictionary = useMetricStore((state) => state.dictionary);
  const bindings = useMetricStore((state) => state.bindings);
  const labelOf = useMetricStore((state) => state.labelOf);
  const refreshBindings = useMetricStore((state) => state.refreshBindings);
  const refreshOptions = useMetricStore((state) => state.refreshOptions);

  const [semanticKey, setSemanticKey] = useState('INDOOR_TEMP');
  const [selection, setSelection] = useState<BindingSelection>({
    sourceKind: 'SIMULATION',
    sourceDeviceId: '',
    propertyKey: 'AIR_TEMP',
  });
  const [label, setLabel] = useState('');
  const [unit, setUnit] = useState('');
  const [scaleFactor, setScaleFactor] = useState('1');
  const [offset, setOffset] = useState('0');
  const [priority, setPriority] = useState('100');
  const [isPrimary, setIsPrimary] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    void refreshBindings();
    void refreshOptions();
  }, [refreshBindings, refreshOptions]);

  const metrics = dictionary.groups.flatMap((group) => group.metrics).filter((item) => !item.deprecated);
  const definition = metrics.find((item) => item.key === semanticKey);
  const conflicts = selection.propertyKey
    ? bindings.filter((item) => item.propertyKey === selection.propertyKey && item.semanticKey !== semanticKey)
    : [];

  const save = async () => {
    if (!selection.propertyKey) {
      pushToast('请选择或填写属性', 'error');
      return;
    }
    setSaving(true);
    try {
      const payload: MetricBindingInput = {
        semanticKey,
        sourceKind: selection.sourceKind,
        sourceDeviceId: selection.sourceDeviceId || null,
        propertyKey: selection.propertyKey,
        label: label.trim() || null,
        unit: unit || definition?.unit || '',
        scaleFactor: Number(scaleFactor) || 1,
        offset: Number(offset) || 0,
        priority: Number(priority) || 100,
        isPrimary,
      };
      await metricBindingsApi.create(payload);
      pushToast('指标绑定已保存', 'success');
      await refreshBindings();
    } catch (reason) {
      pushToast(reason instanceof Error ? reason.message : '保存失败', 'error');
    } finally {
      setSaving(false);
    }
  };

  const setPrimary = async (id: number) => {
    try {
      await metricBindingsApi.setPrimary(id);
      await refreshBindings();
      pushToast('已设为首选绑定', 'success');
    } catch (reason) {
      pushToast(reason instanceof Error ? reason.message : '操作失败', 'error');
    }
  };

  const remove = async (id: number) => {
    try {
      await metricBindingsApi.remove(id);
      await refreshBindings();
      pushToast('绑定已删除', 'success');
    } catch (reason) {
      pushToast(reason instanceof Error ? reason.message : '删除失败', 'error');
    }
  };

  const reset = async () => {
    try {
      await metricBindingsApi.reset();
      await refreshBindings();
      pushToast('已恢复默认仿真绑定', 'success');
    } catch (reason) {
      pushToast(reason instanceof Error ? reason.message : '恢复失败', 'error');
    }
  };

  return (
    <div>
      <div style={{ display: 'grid', gap: 12, marginBottom: 18 }}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 10 }}>
          <TextField
            select
            label="语义指标"
            size="small"
            value={semanticKey}
            onChange={(event) => {
              const key = event.target.value;
              setSemanticKey(key);
              setUnit(metrics.find((item) => item.key === key)?.unit ?? '');
            }}
          >
            {dictionary.groups.map((group) => [
              <MenuItem disabled key={`g-${group.key}`} value={`g-${group.key}`}>
                {group.label}
              </MenuItem>,
              ...group.metrics
                .filter((item) => !item.deprecated)
                .map((item) => (
                  <MenuItem key={item.key} value={item.key}>
                    {item.label}
                  </MenuItem>
                )),
            ])}
          </TextField>
          <TextField label="显示别名（可选）" size="small" value={label} onChange={(e) => setLabel(e.target.value)} />
          <TextField label="单位" size="small" value={unit} onChange={(e) => setUnit(e.target.value)} />
        </div>

        <BindingOptionSelect value={selection} onChange={setSelection} />

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: 10 }}>
          <TextField label="缩放系数" size="small" value={scaleFactor} onChange={(e) => setScaleFactor(e.target.value)} />
          <TextField label="偏移量" size="small" value={offset} onChange={(e) => setOffset(e.target.value)} />
          <TextField label="优先级（越小越优先）" size="small" value={priority} onChange={(e) => setPriority(e.target.value)} />
          <Button variant="outlined" onClick={() => setIsPrimary((prev) => !prev)}>
            {isPrimary ? '✓ 设为首选' : '设为首选'}
          </Button>
        </div>

        {conflicts.length > 0 && (
          <div style={{ color: 'var(--warn)', fontSize: 14 }}>
            ⚠ 属性「{selection.propertyKey}」已绑定到 {conflicts.length} 个其他指标：
            {conflicts.map((item) => labelOf(item.semanticKey)).join('、')}
          </div>
        )}

        <div>
          <Button variant="contained" startIcon={<AddIcon />} disabled={saving} onClick={() => void save()}>
            {saving ? '保存中…' : '添加绑定'}
          </Button>
        </div>
      </div>

      <div style={{ borderTop: '1px solid var(--line)', paddingTop: 14 }}>
        {bindings.length === 0 ? (
          <div style={{ color: 'var(--text-3)', fontSize: 14 }}>暂无绑定</div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            {bindings.map((item) => (
              <div
                key={item.id}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 10,
                  flexWrap: 'wrap',
                  padding: '10px 12px',
                  border: '1px solid var(--line)',
                  borderRadius: 'var(--radius)',
                  background: 'var(--surface-2)',
                }}
              >
                <span style={{ minWidth: 100, color: item.isPrimary ? 'var(--accent)' : 'var(--text)' }}>
                  {item.isPrimary ? '● ' : '○ '}{labelOf(item.semanticKey)}
                </span>
                <span style={{ flex: 1, color: 'var(--text-2)', fontSize: 14 }}>
                  {item.sourceKind} · {item.sourceDeviceId ?? '无设备'} · {item.propertyKey} · 优先级 {item.priority}
                </span>
                {!item.isPrimary && (
                  <Button size="small" onClick={() => void setPrimary(item.id)}>设为首选</Button>
                )}
                <Button size="small" color="error" onClick={() => void remove(item.id)}>删除</Button>
              </div>
            ))}
          </div>
        )}
        <div style={{ marginTop: 14 }}>
          <Button size="small" onClick={() => void reset()}>恢复默认绑定</Button>
        </div>
      </div>
    </div>
  );
}

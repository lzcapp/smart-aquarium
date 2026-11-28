/** 单个自定义开关卡片：SWITCH 二态按钮、LEVEL 档位下拉、GAUGE 进度条+倒计时。 */
import { Button, Chip, CircularProgress, LinearProgress } from '@mui/material';
import type { CustomSwitch } from '@/types/switch';
import { CONTROL_KIND_LABEL, RUNTIME_STATE_LABEL } from '@/types/switch';
import LevelSelect from './LevelSelect';

interface CustomSwitchCardProps {
  item: CustomSwitch;
  busy: boolean;
  onToggle: (item: CustomSwitch, command: 'ON' | 'OFF') => void;
  onLevel: (item: CustomSwitch, value: string | number) => void;
  onEdit: (item: CustomSwitch) => void;
  onDelete: (item: CustomSwitch) => void;
  onMove: (item: CustomSwitch, direction: -1 | 1) => void;
}

/** 依据新鲜度阈值与时长给出倒计时文案。 */
function countdown(item: CustomSwitch): string {
  if (!item.gaugeMetricKey || item.currentValue === null || item.currentValue === undefined) {
    return '';
  }
  const hours = Number(item.currentValue);
  if (!Number.isFinite(hours)) {
    return '';
  }
  return item.gaugeMetricKey.includes('HOURS') ? `约 ${Math.round(hours)} 小时后到期` : '';
}

export default function CustomSwitchCard({
  item,
  busy,
  onToggle,
  onLevel,
  onEdit,
  onDelete,
  onMove,
}: CustomSwitchCardProps) {
  const unknown = item.runtimeState === 'UNKNOWN' || item.runtimeState === null;

  return (
    <div
      style={{
        padding: 18,
        background: 'var(--surface)',
        border: '1px solid var(--line)',
        borderRadius: 'var(--radius)',
        display: 'flex',
        flexDirection: 'column',
        gap: 12,
        minWidth: 0,
      }}
    >
      <div style={{ display: 'flex', alignItems: 'flex-start', gap: 10 }}>
        <span style={{ fontFamily: 'var(--serif)', fontSize: 18, flex: 1, minWidth: 0 }}>
          {item.name}
        </span>
        <Chip
          size="small"
          variant="outlined"
          label={CONTROL_KIND_LABEL[item.controlKind]}
          style={{ fontSize: 10, color: 'var(--text-3)', borderColor: 'var(--line)' }}
        />
      </div>

      <div style={{ color: 'var(--text-3)', fontSize: 12 }}>
        {item.category} · {item.sourceKind}
        {item.stale ? ' · 数据偏旧' : ''}
      </div>

      {/* SWITCH：二态按钮 + 二次确认由父层 onToggle 处理 */}
      {item.controlKind === 'SWITCH' && (
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
          <Button
            variant={item.runtimeState === 'ON' ? 'contained' : 'outlined'}
            disabled={busy || unknown}
            onClick={() => onToggle(item, 'ON')}
            sx={{ minHeight: 44, minWidth: 72, background: item.runtimeState === 'ON' ? 'var(--accent)' : undefined, color: item.runtimeState === 'ON' ? '#1a150d' : undefined }}
          >
            开
          </Button>
          <Button
            variant={item.runtimeState === 'OFF' ? 'contained' : 'outlined'}
            disabled={busy || unknown}
            onClick={() => onToggle(item, 'OFF')}
            sx={{ minHeight: 44, minWidth: 72 }}
          >
            关
          </Button>
          <span style={{ fontSize: 12, color: unknown ? 'var(--warn)' : 'var(--text-2)' }}>
            {RUNTIME_STATE_LABEL[item.runtimeState ?? 'UNKNOWN']}
          </span>
        </div>
      )}

      {/* LEVEL：档位下拉 */}
      {item.controlKind === 'LEVEL' && (
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <LevelSelect
            value={item.currentValue}
            options={item.options}
            disabled={busy}
            onChange={(value) => onLevel(item, value)}
          />
          {item.currentValueLabel && (
            <span style={{ fontSize: 12, color: 'var(--text-2)' }}>{item.currentValueLabel}</span>
          )}
        </div>
      )}

      {/* GAUGE：只读进度条 + 倒计时，不展示控制按钮 */}
      {item.controlKind === 'GAUGE' && (
        <div>
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12, marginBottom: 6 }}>
            <span style={{ color: 'var(--text-2)' }}>{item.currentValueLabel ?? '未知'}</span>
            <span style={{ color: 'var(--text-3)' }}>{countdown(item)}</span>
          </div>
          {item.currentValue !== null && item.currentValue !== undefined && !item.gaugeMetricKey?.includes('HOURS') ? (
            <LinearProgress
              variant="determinate"
              value={Math.max(0, Math.min(100, Number(item.currentValue) || 0))}
              sx={{ height: 6, borderRadius: 3, background: 'var(--surface-2)' }}
            />
          ) : (
            <span style={{ fontSize: 12, color: 'var(--text-3)' }}>只读量表</span>
          )}
        </div>
      )}

      {busy && <CircularProgress size={16} style={{ color: 'var(--accent)' }} />}

      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginTop: 'auto', paddingTop: 8, borderTop: '1px solid var(--line)' }}>
        <Button size="small" onClick={() => onEdit(item)} sx={{ minHeight: 44, color: 'var(--text-2)' }}>编辑</Button>
        <Button size="small" onClick={() => onDelete(item)} sx={{ minHeight: 44, color: 'var(--danger)' }}>删除</Button>
        <Button size="small" onClick={() => onMove(item, -1)} sx={{ minHeight: 44, color: 'var(--text-3)' }}>上移</Button>
        <Button size="small" onClick={() => onMove(item, 1)} sx={{ minHeight: 44, color: 'var(--text-3)' }}>下移</Button>
      </div>
    </div>
  );
}

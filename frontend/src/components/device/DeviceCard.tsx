import { useState } from 'react';
import { Button } from '@mui/material';
import type { Device, DeviceCommand } from '@/types/device';
import { DEVICE_TYPE_LABEL } from '@/types/device';
import { SOURCE_LABEL } from '@/types/reading';
import StatusDot from '@/components/common/StatusDot';
import ConfirmDialog from '@/components/common/ConfirmDialog';

interface DeviceCardProps {
  device: Device;
  simulation: boolean;
  onCommand: (device: Device, command: DeviceCommand) => Promise<void>;
}

/** 设备卡片：属性、在线状态、开关（演示标注）与二次确认。 */
export default function DeviceCard({ device, simulation, onCommand }: DeviceCardProps) {
  const [pending, setPending] = useState<DeviceCommand | null>(null);
  const [busy, setBusy] = useState(false);
  const power = device.properties.powerW;
  const state = String(device.properties.state ?? (device.online ? 'ON' : 'OFF'));

  const confirm = async () => {
    if (!pending) return;
    setBusy(true);
    try {
      await onCommand(device, pending);
    } finally {
      setBusy(false);
      setPending(null);
    }
  };

  return (
    <div
      style={{
        background: 'var(--surface)',
        border: '1px solid var(--line)',
        borderRadius: 'var(--radius)',
        padding: 18,
        minWidth: 0,
      }}
    >
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: 8 }}>
        <div>
          <div style={{ fontFamily: 'var(--serif)', fontSize: 16 }}>{device.name}</div>
          <div style={{ fontSize: 10, color: 'var(--text-3)', marginTop: 3 }}>
            {DEVICE_TYPE_LABEL[device.type]} · {SOURCE_LABEL[device.source]}
          </div>
        </div>
        <StatusDot state={device.online} />
      </div>

      <div style={{ display: 'flex', alignItems: 'baseline', gap: 8, marginTop: 20 }}>
        <span className="tnum" style={{ fontFamily: 'var(--serif)', fontSize: 30, color: 'var(--text)' }}>
          {typeof power === 'number' ? power.toFixed(1) : '—'}
        </span>
        <span style={{ fontSize: 11, color: 'var(--text-3)' }}>W</span>
      </div>
      <div style={{ fontSize: 11, color: 'var(--text-3)', marginTop: 4 }}>
        当前状态：{state === 'ON' ? '运行中' : '已关闭'}
        {device.properties.targetBand ? ` · 目标 ${device.properties.targetBand}` : ''}
      </div>

      <div style={{ display: 'flex', gap: 8, marginTop: 18 }}>
        <Button size="small" variant="contained" fullWidth disabled={busy} onClick={() => setPending('ON')}>
          打开
        </Button>
        <Button size="small" fullWidth disabled={busy} onClick={() => setPending('OFF')}>
          关闭
        </Button>
      </div>
      {simulation && (
        <div style={{ fontSize: 10, color: 'var(--accent)', marginTop: 10 }}>
          演示模式：按钮可用，但不会向真实设备下发指令
        </div>
      )}

      <ConfirmDialog
        open={pending !== null}
        title={pending === 'ON' ? `打开${device.name}` : `关闭${device.name}`}
        description={
          simulation
            ? '当前处于演示模式，本次操作仅模拟执行，不会控制真实设备。是否继续？'
            : `即将向${SOURCE_LABEL[device.source]}下发「${pending}」指令，是否确认？`
        }
        confirmText="确认执行"
        danger={pending === 'OFF'}
        onConfirm={() => void confirm()}
        onCancel={() => setPending(null)}
      />
    </div>
  );
}

import type { Device, DeviceCommand } from '@/types/device';
import DeviceCard from './DeviceCard';
import EmptyState from '@/components/common/EmptyState';

interface DeviceGridProps {
  devices: Device[];
  simulation: boolean;
  onCommand: (device: Device, command: DeviceCommand) => Promise<void>;
}

/** 设备卡片网格。 */
export default function DeviceGrid({ devices, simulation, onCommand }: DeviceGridProps) {
  if (!devices.length) {
    return <EmptyState text="当前数据源没有发现设备" />;
  }
  return (
    <div
      style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fill, minmax(240px, 1fr))',
        gap: 'var(--gap-card)',
      }}
    >
      {devices.map((device) => (
        <DeviceCard key={device.id} device={device} simulation={simulation} onCommand={onCommand} />
      ))}
    </div>
  );
}

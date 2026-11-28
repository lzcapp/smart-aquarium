/** 自定义开关网格：三档响应式，空列表由父层显示引导。 */
import type { CustomSwitch } from '@/types/switch';
import CustomSwitchCard from './CustomSwitchCard';

interface CustomSwitchGridProps {
  items: CustomSwitch[];
  busyId: number | null;
  onToggle: (item: CustomSwitch, command: 'ON' | 'OFF') => void;
  onLevel: (item: CustomSwitch, value: string | number) => void;
  onEdit: (item: CustomSwitch) => void;
  onDelete: (item: CustomSwitch) => void;
  onMove: (item: CustomSwitch, direction: -1 | 1) => void;
}

export default function CustomSwitchGrid(props: CustomSwitchGridProps) {
  const { items } = props;
  return (
    <div
      style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fill, minmax(min(100%, 260px), 1fr))',
        gap: 'var(--gap-card)',
      }}
    >
      {items.map((item) => (
        <CustomSwitchCard key={item.id} item={item} busy={props.busyId === item.id} {...props} />
      ))}
    </div>
  );
}

/** 档位选择器：移动端原生 select，避免下拉溢出。 */
import type { SwitchOption } from '@/types/switch';

interface LevelSelectProps {
  value: string | number | null;
  options: SwitchOption[];
  disabled?: boolean;
  onChange: (value: string | number) => void;
}

export default function LevelSelect({ value, options, disabled, onChange }: LevelSelectProps) {
  return (
    <select
      aria-label="选择档位"
      value={value === null ? '' : String(value)}
      disabled={disabled}
      onChange={(event) => {
        const raw = event.target.value;
        const match = options.find((option) => String(option.value) === raw);
        onChange(match ? match.value : raw);
      }}
      style={{
        minHeight: 44,
        minWidth: 120,
        padding: '0 10px',
        fontSize: 16,
        color: 'var(--text)',
        background: 'var(--surface-2)',
        border: '1px solid var(--line)',
        borderRadius: 'var(--radius)',
      }}
    >
      <option value="">选择档位…</option>
      {options.map((option) => (
        <option key={String(option.value)} value={String(option.value)}>
          {option.label}
        </option>
      ))}
    </select>
  );
}

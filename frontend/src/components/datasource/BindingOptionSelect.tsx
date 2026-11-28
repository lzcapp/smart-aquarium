import { MenuItem, TextField } from '@mui/material';
import { useMetricStore } from '@/store/useMetricStore';
import type { SourceOption } from '@/types/metric';

export interface BindingSelection {
  sourceKind: SourceOption['kind'];
  sourceDeviceId: string;
  propertyKey: string;
}

interface BindingOptionSelectProps {
  value: BindingSelection;
  onChange: (value: BindingSelection) => void;
  disabled?: boolean;
}

/** 来源 → 设备 → 属性 三级级联选择；选项来自 /api/metric-bindings/options。 */
export default function BindingOptionSelect({ value, onChange, disabled = false }: BindingOptionSelectProps) {
  const options = useMetricStore((state) => state.options);
  const sources = options?.sources ?? [];
  const selectedSource = sources.find((source) => source.kind === value.sourceKind);
  const devices = selectedSource?.devices ?? [];
  const selectedDevice = devices.find((device) => device.id === value.sourceDeviceId);
  const properties = selectedDevice?.properties ?? [];
  const virtualProperties = options?.virtualProperties ?? [];

  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 10 }}>
      <TextField
        select
        label="数据来源"
        size="small"
        disabled={disabled}
        value={value.sourceKind}
        onChange={(event) =>
          onChange({
            sourceKind: event.target.value as SourceOption['kind'],
            sourceDeviceId: '',
            propertyKey: '',
          })
        }
      >
        {sources.map((source) => (
          <MenuItem key={source.kind} value={source.kind}>
            {source.name}{source.configured ? '' : '（未配置）'}
          </MenuItem>
        ))}
      </TextField>

      <TextField
        select
        label="设备"
        size="small"
        disabled={disabled || devices.length === 0}
        value={value.sourceDeviceId}
        onChange={(event) => onChange({ ...value, sourceDeviceId: event.target.value, propertyKey: '' })}
        helperText={devices.length === 0 ? '该来源无需选择设备' : undefined}
      >
        {devices.map((device) => (
          <MenuItem key={device.id} value={device.id}>
            {device.name}
          </MenuItem>
        ))}
      </TextField>

      <TextField
        select
        label="属性"
        size="small"
        disabled={disabled}
        value={value.propertyKey}
        onChange={(event) => onChange({ ...value, propertyKey: event.target.value })}
      >
        {properties.map((property) => (
          <MenuItem key={property.key} value={property.key}>
            {property.label}（{property.key}）
          </MenuItem>
        ))}
        {properties.length === 0 &&
          virtualProperties.map((key) => (
            <MenuItem key={key} value={key}>
              {key}（虚拟属性）
            </MenuItem>
          ))}
      </TextField>
    </div>
  );
}

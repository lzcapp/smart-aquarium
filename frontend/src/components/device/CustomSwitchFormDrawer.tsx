/** 新增/编辑开关抽屉：<768px 底部全宽抽屉，桌面右侧抽屉；输入框 font-size≥16px 防 iOS 缩放。 */
import { useEffect, useState, type FormEvent } from 'react';
import { Button, Drawer, MenuItem, Switch as MuiSwitch, TextField } from '@mui/material';
import { useMediaQuery } from '@/hooks/useMediaQuery';
import { switchesApi, type SwitchCreatePayload } from '@/api/switches';
import { useAppStore } from '@/store/useAppStore';
import { useAuthStore } from '@/store/useAuthStore';
import type { CustomSwitch, SwitchCatalog, SwitchOption } from '@/types/switch';

interface CustomSwitchFormDrawerProps {
  open: boolean;
  onClose: () => void;
  editing: CustomSwitch | null;
  catalog: SwitchCatalog | null;
  metricKeys: string[];
  onSaved: () => void;
}

export default function CustomSwitchFormDrawer({
  open,
  onClose,
  editing,
  catalog,
  metricKeys,
  onSaved,
}: CustomSwitchFormDrawerProps) {
  const { isMobile } = useMediaQuery();
  const pushToast = useAppStore((state) => state.pushToast);
  const user = useAuthStore((state) => state.user);
  const [saving, setSaving] = useState(false);
  const [name, setName] = useState('');
  const [category, setCategory] = useState('SOCKET');
  const [iconKey, setIconKey] = useState('power');
  const [controlKind, setControlKind] = useState('SWITCH');
  const [sourceKind, setSourceKind] = useState('CLOUD');
  const [externalId, setExternalId] = useState('');
  const [configRef, setConfigRef] = useState('');
  const [valueUnit, setValueUnit] = useState('');
  const [gaugeMetricKey, setGaugeMetricKey] = useState('');
  const [optionsText, setOptionsText] = useState('');
  const [typicalPowerW, setTypicalPowerW] = useState('0');
  const [enabled, setEnabled] = useState(true);

  useEffect(() => {
    if (!open) {
      return;
    }
    if (editing) {
      setName(editing.name);
      setCategory(editing.category);
      setIconKey(editing.iconKey);
      setControlKind(editing.controlKind);
      setSourceKind(editing.sourceKind);
      setExternalId(editing.externalId ?? '');
      setConfigRef(editing.configRef ?? '');
      setValueUnit(editing.valueUnit ?? '');
      setGaugeMetricKey(editing.gaugeMetricKey ?? '');
      setOptionsText(editing.optionsJson ?? '');
      setTypicalPowerW(String(editing.typicalPowerW ?? 0));
      setEnabled(editing.enabled);
    } else {
      setName('');
      setCategory('SOCKET');
      setIconKey('power');
      setControlKind('SWITCH');
      setSourceKind('CLOUD');
      setExternalId('');
      setConfigRef('');
      setValueUnit('');
      setGaugeMetricKey('');
      setOptionsText('');
      setTypicalPowerW('0');
      setEnabled(true);
    }
  }, [open, editing]);

  const chooseCategory = (key: string) => {
    setCategory(key);
    const found = catalog?.categories.find((item) => item.key === key);
    if (found) {
      setControlKind(found.defaultControlMode);
      if (found.iconKeys.length > 0) {
        setIconKey(found.iconKeys[0]);
      }
    }
  };

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (controlKind === 'LEVEL') {
      try {
        const parsed = JSON.parse(optionsText || '[]') as SwitchOption[];
        if (!Array.isArray(parsed) || parsed.length === 0) {
          throw new Error('empty');
        }
      } catch {
        pushToast('档位选项必须是非空 JSON 数组，如 [{"value":2,"label":"二档"}]', 'error');
        return;
      }
    }
    setSaving(true);
    try {
      const payload: SwitchCreatePayload = {
        name: name.trim(),
        category,
        iconKey,
        controlKind,
        sourceKind,
        externalId: externalId.trim() || null,
        configRef: configRef.trim() || null,
        valueUnit: valueUnit.trim() || null,
        gaugeMetricKey: gaugeMetricKey || null,
        optionsJson: controlKind === 'LEVEL' ? optionsText : null,
        typicalPowerW: Number(typicalPowerW) || 0,
        enabled,
      };
      if (editing) {
        await switchesApi.update(editing.id, payload);
        pushToast('开关已更新', 'success');
      } else {
        await switchesApi.create(payload);
        pushToast('开关已创建', 'success');
      }
      onSaved();
      onClose();
    } catch (reason) {
      pushToast(reason instanceof Error ? reason.message : '保存失败', 'error');
    } finally {
      setSaving(false);
    }
  };

  const inputStyle = { fontSize: 16 };

  return (
    <Drawer
      anchor={isMobile ? 'bottom' : 'right'}
      open={open}
      onClose={onClose}
      PaperProps={{
        style: {
          background: 'var(--surface)',
          border: '1px solid var(--line)',
          maxHeight: isMobile ? '92dvh' : '100vh',
          width: isMobile ? '100%' : 400,
          padding: 20,
          overflowY: 'auto',
        },
      }}
    >
      <form onSubmit={(event) => void submit(event)}>
        <div style={{ fontFamily: 'var(--serif)', fontSize: 22, marginBottom: 20 }}>
          {editing ? '编辑开关' : '新增开关'}
        </div>

        <TextField
          fullWidth
          label="开关名称"
          value={name}
          onChange={(event) => setName(event.target.value)}
          margin="normal"
          required
          inputProps={inputStyle}
        />

        <TextField
          fullWidth
          select
          label="设备分类"
          value={category}
          onChange={(event) => chooseCategory(event.target.value)}
          margin="normal"
          inputProps={inputStyle}
        >
          {(catalog?.categories ?? []).map((item) => (
            <MenuItem key={item.key} value={item.key}>
              {item.label}
            </MenuItem>
          ))}
        </TextField>

        <TextField
          fullWidth
          select
          label="控制模式"
          value={controlKind}
          onChange={(event) => setControlKind(event.target.value)}
          margin="normal"
          inputProps={inputStyle}
        >
          <MenuItem value="SWITCH">开关（开/关）</MenuItem>
          <MenuItem value="LEVEL">档位（如水泵二档）</MenuItem>
          <MenuItem value="GAUGE">量表（只读）</MenuItem>
        </TextField>

        {controlKind === 'LEVEL' && (
          <TextField
            fullWidth
            multiline
            minRows={3}
            label='档位选项 JSON，如 [{"value":2,"label":"二档"}]'
            value={optionsText}
            onChange={(event) => setOptionsText(event.target.value)}
            margin="normal"
            inputProps={inputStyle}
          />
        )}

        {controlKind === 'GAUGE' && (
          <TextField
            fullWidth
            select
            label="绑定的语义指标"
            value={gaugeMetricKey}
            onChange={(event) => setGaugeMetricKey(event.target.value)}
            margin="normal"
            inputProps={inputStyle}
          >
            {metricKeys.map((key) => (
              <MenuItem key={key} value={key}>
                {key}
              </MenuItem>
            ))}
          </TextField>
        )}

        <TextField
          fullWidth
          select
          label="数据来源"
          value={sourceKind}
          onChange={(event) => setSourceKind(event.target.value)}
          margin="normal"
          inputProps={inputStyle}
        >
          <MenuItem value="CLOUD">米家云端</MenuItem>
          <MenuItem value="LAN">局域网</MenuItem>
        </TextField>

        <TextField
          fullWidth
          label="设备 ID（云端 did 或局域网 external_id）"
          value={externalId}
          onChange={(event) => setExternalId(event.target.value)}
          margin="normal"
          inputProps={inputStyle}
        />
        <TextField
          fullWidth
          label="凭证引用名 config_ref（仅环境变量名，非 IP/token）"
          value={configRef}
          onChange={(event) => setConfigRef(event.target.value)}
          margin="normal"
          inputProps={inputStyle}
        />
        <TextField
          fullWidth
          label="单位（如 % / h / 档）"
          value={valueUnit}
          onChange={(event) => setValueUnit(event.target.value)}
          margin="normal"
          inputProps={inputStyle}
        />
        <TextField
          fullWidth
          label="典型功率（W）"
          type="number"
          value={typicalPowerW}
          onChange={(event) => setTypicalPowerW(event.target.value)}
          margin="normal"
          inputProps={{ ...inputStyle, min: 0, inputMode: 'decimal' as const }}
        />

        <div style={{ display: 'flex', alignItems: 'center', gap: 10, margin: '16px 0' }}>
          <MuiSwitch checked={enabled} onChange={(event) => setEnabled(event.target.checked)} />
          <span style={{ fontSize: 14, color: 'var(--text-2)' }}>启用</span>
        </div>

        {!user && (
          <div style={{ fontSize: 12, color: 'var(--warn)', marginBottom: 12 }}>
            未登录，无法保存开关。
          </div>
        )}

        <div style={{ display: 'flex', gap: 10, justifyContent: 'flex-end', marginTop: 20 }}>
          <Button onClick={onClose} sx={{ minHeight: 44, color: 'var(--text-2)' }}>取消</Button>
          <Button
            type="submit"
            variant="contained"
            disabled={saving || !user}
            sx={{ minHeight: 44, minWidth: 88, background: 'var(--accent)', color: '#1a150d' }}
          >
            {saving ? '保存中…' : '保存'}
          </Button>
        </div>
      </form>
    </Drawer>
  );
}

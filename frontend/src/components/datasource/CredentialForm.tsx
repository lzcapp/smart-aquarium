import { useState } from 'react';
import { Button, TextField } from '@mui/material';
import { datasourceApi } from '@/api/datasource';
import { useAppStore } from '@/store/useAppStore';
import type { CredentialFields } from '@/types/datasource';
import TestConnectionButton from './TestConnectionButton';

interface CredentialFormProps {
  kind: 'CLOUD' | 'LAN';
}

/** 凭证表单：只写不回显，输入始终为空，展示脱敏占位说明。 */
export default function CredentialForm({ kind }: CredentialFormProps) {
  const pushToast = useAppStore((state) => state.pushToast);
  const [fields, setFields] = useState<CredentialFields>({});
  const [saving, setSaving] = useState(false);

  const set = (key: keyof CredentialFields, value: string) =>
    setFields((prev) => ({ ...prev, [key]: value }));

  const save = async () => {
    const filled = Object.values(fields).some((value) => Boolean(value && value.trim()));
    if (!filled) {
      pushToast('请先填写至少一项凭证', 'error');
      return;
    }
    setSaving(true);
    try {
      const result = await datasourceApi.saveCredentials({ kind, fields });
      pushToast(result.message, 'success');
      setFields({});
      await datasourceApi.refresh().then((status) => {
        useAppStore.getState().setSourceStatus(status);
      });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      {kind === 'CLOUD' ? (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 12 }}>
          <TextField label="userId" type="password" autoComplete="off" value={fields.userId ?? ''} onChange={(e) => set('userId', e.target.value)} fullWidth />
          <TextField label="ssecurity" type="password" autoComplete="off" value={fields.ssecurity ?? ''} onChange={(e) => set('ssecurity', e.target.value)} fullWidth />
          <TextField label="deviceId" type="password" autoComplete="off" value={fields.deviceId ?? ''} onChange={(e) => set('deviceId', e.target.value)} fullWidth />
          <TextField label="serviceToken" type="password" autoComplete="off" value={fields.serviceToken ?? ''} onChange={(e) => set('serviceToken', e.target.value)} fullWidth />
        </div>
      ) : (
        <TextField
          label="设备配置 JSON"
          placeholder='[{"name":"过滤泵插座","ip":"192.168.1.23","token":"...","type":"SMART_PLUG"}]'
          value={fields.lanDevicesJson ?? ''}
          onChange={(e) => set('lanDevicesJson', e.target.value)}
          multiline
          minRows={3}
          fullWidth
        />
      )}

      <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap', marginTop: 14 }}>
        <Button size="small" variant="contained" disabled={saving} onClick={() => void save()}>
          {saving ? '保存中…' : '保存凭证'}
        </Button>
        <TestConnectionButton kind={kind} />
      </div>
      <div style={{ fontSize: 10, color: 'var(--text-3)', marginTop: 10, lineHeight: 1.8 }}>
        凭证仅写入项目根目录 .env（权限 0600），不会入库、不写入日志、不回显到前端；
        留空可清空对应配置项。
      </div>
    </div>
  );
}

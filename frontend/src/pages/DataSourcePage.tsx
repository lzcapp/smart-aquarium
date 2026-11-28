import { useState } from 'react';
import { Button, ToggleButton, ToggleButtonGroup } from '@mui/material';
import RefreshIcon from '@mui/icons-material/Refresh';
import { datasourceApi } from '@/api/datasource';
import SectionHeading from '@/components/layout/SectionHeading';
import Panel from '@/components/common/Panel';
import SourceStatusList from '@/components/datasource/SourceStatusList';
import CredentialForm from '@/components/datasource/CredentialForm';
import MetricBindingEditor from '@/components/datasource/MetricBindingEditor';
import MetricDefinitionEditor from '@/components/datasource/MetricDefinitionEditor';
import { useAppStore } from '@/store/useAppStore';
import { SOURCE_KIND_LABEL, SOURCE_MODE_LABEL } from '@/types/datasource';
import type { SourceMode } from '@/types/datasource';

/** 06 数据源设置页。 */
export default function DataSourcePage() {
  const status = useAppStore((state) => state.sourceStatus);
  const setSourceStatus = useAppStore((state) => state.setSourceStatus);
  const refreshStatus = useAppStore((state) => state.refreshStatus);
  const pushToast = useAppStore((state) => state.pushToast);
  const [changing, setChanging] = useState(false);

  const changeMode = async (_: unknown, value: SourceMode | null) => {
    if (!value || changing) return;
    setChanging(true);
    try {
      const next = await datasourceApi.setMode(value);
      setSourceStatus(next);
      pushToast(`已切换为${SOURCE_MODE_LABEL[value]}`, 'success');
    } catch (reason) {
      pushToast(reason instanceof Error ? reason.message : '切换失败', 'error');
    } finally {
      setChanging(false);
    }
  };

  const refresh = async () => {
    try {
      const next = await datasourceApi.refresh();
      setSourceStatus(next);
      pushToast('数据源状态已刷新', 'success');
    } catch (reason) {
      pushToast(reason instanceof Error ? reason.message : '刷新失败', 'error');
    }
  };

  return (
    <div>
      <SectionHeading
        number="06"
        title="数据源设置"
        extra={
          <Button size="small" startIcon={<RefreshIcon />} onClick={() => void refresh()}>
            重新探测
          </Button>
        }
      />

      <Panel style={{ marginBottom: 'var(--gap-section)' }}>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'center', marginBottom: 18 }}>
          <div>
            <div style={{ fontSize: 10, letterSpacing: 2, color: 'var(--text-3)' }}>ACTIVE SOURCE / 当前生效</div>
            <div style={{ fontFamily: 'var(--serif)', fontSize: 21, marginTop: 4, color: status?.isSimulation ? 'var(--accent)' : 'var(--ok)' }}>
              {status ? SOURCE_KIND_LABEL[status.activeSource] : '检测中…'}
            </div>
          </div>
          <div style={{ flex: 1 }} />
          <div style={{ fontSize: 11, color: 'var(--text-3)', maxWidth: 400 }}>
            {status?.degradedReason ?? '未发生降级'}
          </div>
        </div>
        <SourceStatusList sources={status?.sources ?? []} activeSource={status?.activeSource ?? null} />
      </Panel>

      <SectionHeading number="07" title="米家云端凭证" />
      <Panel style={{ marginBottom: 'var(--gap-section)' }}>
        <CredentialForm kind="CLOUD" />
      </Panel>

      <SectionHeading number="08" title="局域网 miIO 凭证" />
      <Panel style={{ marginBottom: 'var(--gap-section)' }}>
        <CredentialForm kind="LAN" />
      </Panel>

      <SectionHeading number="09" title="运行模式" />
      <Panel>
        <ToggleButtonGroup
          size="small"
          exclusive
          value={status?.mode ?? 'AUTO'}
          onChange={(event, value) => void changeMode(event, value)}
          disabled={changing}
          sx={{ flexWrap: 'wrap' }}
        >
          {(Object.keys(SOURCE_MODE_LABEL) as SourceMode[]).map((mode) => (
            <ToggleButton key={mode} value={mode} sx={{ px: 2 }}>
              {SOURCE_MODE_LABEL[mode]}
            </ToggleButton>
          ))}
        </ToggleButtonGroup>
        <div style={{ fontSize: 11, color: 'var(--text-3)', marginTop: 14, lineHeight: 1.9 }}>
          自动模式会优先探测米家云端与局域网；均未配置或连续失败时自动落到仿真源，
          界面顶栏将常驻「演示模式 · 仿真数据」徽标。凭证写入后无需重启即可生效；
          也可点击右上角「重新探测」手动刷新。
          <br />
          <button
            type="button"
            onClick={() => void refreshStatus()}
            style={{ background: 'transparent', border: 'none', color: 'var(--accent)', padding: 0, cursor: 'pointer', fontSize: 11 }}
          >
            立即同步状态
          </button>
        </div>
      </Panel>

      <div style={{ marginTop: 'var(--gap-section)' }}>
        <SectionHeading number="10" title="指标绑定" extra={<span style={{ fontSize: 10, color: 'var(--text-3)' }}>指定设备属性对应的语义指标</span>} />
        <Panel>
          <MetricBindingEditor />
        </Panel>
      </div>

      <div style={{ marginTop: 'var(--gap-section)' }}>
        <SectionHeading number="11" title="指标定义" extra={<span style={{ fontSize: 10, color: 'var(--text-3)' }}>自定义语义指标与分组（配置驱动）</span>} />
        <Panel>
          <MetricDefinitionEditor />
        </Panel>
      </div>
    </div>
  );
}

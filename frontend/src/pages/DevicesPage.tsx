/** 05 设备控制页：自定义开关（SWITCH/LEVEL/GAUGE）+ 场景联动；无凭证显示引导空状态。 */
import { useState } from 'react';
import { Button } from '@mui/material';
import { useNavigate } from 'react-router-dom';
import switchesApi, { type SwitchListResponse } from '@/api/switches';
import { settingsApi } from '@/api/settings';
import { useApi } from '@/hooks/useApi';
import { useAppStore } from '@/store/useAppStore';
import { useMetricStore } from '@/store/useMetricStore';
import SectionHeading from '@/components/layout/SectionHeading';
import Panel from '@/components/common/Panel';
import Loading from '@/components/common/Loading';
import EmptyState from '@/components/common/EmptyState';
import ConfirmDialog from '@/components/common/ConfirmDialog';
import CustomSwitchGrid from '@/components/device/CustomSwitchGrid';
import CustomSwitchFormDrawer from '@/components/device/CustomSwitchFormDrawer';
import SwitchToolbar from '@/components/device/SwitchToolbar';
import SceneLauncher from '@/components/device/SceneLauncher';
import type { CustomSwitch, SwitchCatalog } from '@/types/switch';

type ConfirmAction =
  | { type: 'toggle'; item: CustomSwitch; command: 'ON' | 'OFF' }
  | { type: 'delete'; item: CustomSwitch }
  | null;

export default function DevicesPage() {
  const navigate = useNavigate();
  const pushToast = useAppStore((state) => state.pushToast);
  const isSimulation = useAppStore((state) => state.isSimulation);
  const dictionary = useMetricStore((state) => state.dictionary);
  const switches = useApi<SwitchListResponse>(() => switchesApi.list(), []);
  const catalog = useApi<SwitchCatalog>(() => switchesApi.catalog(), []);
  const settings = useApi(() => settingsApi.get(), []);

  const [drawerOpen, setDrawerOpen] = useState(false);
  const [editing, setEditing] = useState<CustomSwitch | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [batchBusy, setBatchBusy] = useState(false);
  const [confirm, setConfirm] = useState<ConfirmAction>(null);

  const items = switches.data?.items ?? [];
  const metricKeys = (dictionary?.groups ?? []).flatMap((group) => group.metrics.map((metric) => metric.key));

  const refresh = async () => {
    await switches.refetch();
  };

  const doCommand = async (item: CustomSwitch, command: string, value?: string | number | null) => {
    setBusyId(item.id);
    try {
      const result = await switchesApi.command(item.id, command, value);
      pushToast(
        result.simulated ? '演示模式：已模拟执行，未控制真实设备' : result.message || '指令已下发',
        result.ok ? 'success' : 'error'
      );
      await refresh();
    } catch (reason) {
      pushToast(reason instanceof Error ? reason.message : '指令下发失败', 'error');
    } finally {
      setBusyId(null);
    }
  };

  const onToggle = (item: CustomSwitch, command: 'ON' | 'OFF') => {
    setConfirm({ type: 'toggle', item, command });
  };

  const onLevel = (item: CustomSwitch, value: string | number) => {
    void doCommand(item, 'SET_LEVEL', value);
  };

  const onDelete = (item: CustomSwitch) => {
    setConfirm({ type: 'delete', item });
  };

  const onMove = async (item: CustomSwitch, direction: -1 | 1) => {
    const index = items.findIndex((row) => row.id === item.id);
    const target = index + direction;
    if (index < 0 || target < 0 || target >= items.length) {
      return;
    }
    const reordered = [...items];
    [reordered[index], reordered[target]] = [reordered[target], reordered[index]];
    try {
      await switchesApi.reorder(reordered.map((row) => row.id));
      await refresh();
    } catch (reason) {
      pushToast(reason instanceof Error ? reason.message : '排序失败', 'error');
    }
  };

  const onBatch = async (command: 'ON' | 'OFF') => {
    setBatchBusy(true);
    try {
      const result = await switchesApi.batch(command, items.filter((item) => item.controlKind === 'SWITCH').map((item) => item.id));
      pushToast(`批量${command === 'ON' ? '开启' : '关闭'}：成功 ${result.succeeded} / 失败 ${result.failed}`, 'info');
      await refresh();
    } catch (reason) {
      pushToast(reason instanceof Error ? reason.message : '批量操作失败', 'error');
    } finally {
      setBatchBusy(false);
    }
  };

  const onImport = async () => {
    try {
      const result = await switchesApi.importDevices();
      pushToast(result.imported > 0 ? `已导入 ${result.imported} 个设备` : '未发现可导入的真实设备，请先配置数据源凭证', result.imported > 0 ? 'success' : 'info');
      await refresh();
    } catch (reason) {
      pushToast(reason instanceof Error ? reason.message : '导入失败', 'error');
    }
  };

  const handleConfirm = async () => {
    if (!confirm) {
      return;
    }
    const action = confirm;
    setConfirm(null);
    if (action.type === 'toggle') {
      await doCommand(action.item, action.command);
    } else {
      try {
        await switchesApi.remove(action.item.id);
        pushToast('开关已删除', 'success');
        await refresh();
      } catch (reason) {
        pushToast(reason instanceof Error ? reason.message : '删除失败', 'error');
      }
    }
  };

  return (
    <div>
      <SectionHeading
        number="05"
        title="设备控制"
        extra={
          <SwitchToolbar
            hasItems={items.length > 0}
            busy={batchBusy}
            onAdd={() => {
              setEditing(null);
              setDrawerOpen(true);
            }}
            onImport={() => void onImport()}
            onBatch={(command) => void onBatch(command)}
            onRefresh={() => void refresh()}
          />
        }
      />

      {switches.loading || catalog.loading ? (
        <Panel><Loading lines={6} /></Panel>
      ) : items.length === 0 ? (
        <Panel>
          <EmptyState text="未配置数据源，暂无可控制的开关" />
          <div style={{ textAlign: 'center', paddingBottom: 20 }}>
            <div style={{ color: 'var(--text-3)', fontSize: 13, marginBottom: 12 }}>
              配置米家云端或局域网凭证后，即可导入设备并自定义开关。
              <br />
              当前无凭证时不展示任何仿真占位设备。
            </div>
            <Button
              variant="outlined"
              onClick={() => navigate('/datasource')}
              sx={{ minHeight: 44, color: 'var(--accent)', borderColor: 'var(--accent)' }}
            >
              前往设置
            </Button>
          </div>
        </Panel>
      ) : (
        <CustomSwitchGrid
          items={items}
          busyId={busyId}
          onToggle={onToggle}
          onLevel={onLevel}
          onEdit={(item) => {
            setEditing(item);
            setDrawerOpen(true);
          }}
          onDelete={onDelete}
          onMove={(item, direction) => void onMove(item, direction)}
        />
      )}

      <div style={{ marginTop: 'var(--gap-section)' }}>
        <SectionHeading number="06" title="场景联动" />
        <Panel>
          <SceneLauncher sceneIds={settings.data?.sceneIds ?? []} simulation={isSimulation} />
        </Panel>
      </div>

      <CustomSwitchFormDrawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        editing={editing}
        catalog={catalog.data}
        metricKeys={metricKeys}
        onSaved={() => void refresh()}
      />

      <ConfirmDialog
        open={confirm !== null}
        title={confirm?.type === 'delete' ? '删除开关' : '确认控制'}
        description={
          confirm?.type === 'delete'
            ? `确定删除「${confirm.item.name}」？此操作不可撤销。`
            : `确定${confirm?.command === 'ON' ? '开启' : '关闭'}「${confirm?.item.name ?? ''}」？`
        }
        confirmText={confirm?.type === 'delete' ? '删除' : '确认'}
        danger={confirm?.type === 'delete'}
        onConfirm={() => void handleConfirm()}
        onCancel={() => setConfirm(null)}
      />
    </div>
  );
}

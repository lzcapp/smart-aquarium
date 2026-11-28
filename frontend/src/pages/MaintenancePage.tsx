import { useState } from 'react';
import { Button, Menu, MenuItem, ToggleButton, ToggleButtonGroup } from '@mui/material';
import AddIcon from '@mui/icons-material/Add';
import FlashOnIcon from '@mui/icons-material/FlashOn';
import { maintenanceApi } from '@/api/maintenance';
import SectionHeading from '@/components/layout/SectionHeading';
import Panel from '@/components/common/Panel';
import Loading from '@/components/common/Loading';
import StatCard from '@/components/common/StatCard';
import ConfirmDialog from '@/components/common/ConfirmDialog';
import MaintenanceList from '@/components/maintenance/MaintenanceList';
import MaintenanceFormDialog from '@/components/maintenance/MaintenanceFormDialog';
import TimelineList from '@/components/timeline/TimelineList';
import WaterChangeFormDrawer from '@/components/water/WaterChangeFormDrawer';
import LivestockEventFormDrawer from '@/components/livestock/LivestockEventFormDrawer';
import { useApi } from '@/hooks/useApi';
import { useAppStore } from '@/store/useAppStore';
import type { MaintenanceInput, MaintenanceTask } from '@/types/maintenance';

/** 04 维护中心页：周期任务打卡 + 类型化快捷记录（换水/加鱼）+ 统一时间线。 */
export default function MaintenancePage() {
  const [view, setView] = useState<'pending' | 'all'>('pending');
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editing, setEditing] = useState<MaintenanceTask | null>(null);
  const [deleting, setDeleting] = useState<MaintenanceTask | null>(null);
  const [timelineKey, setTimelineKey] = useState(0);
  const [quickAnchor, setQuickAnchor] = useState<HTMLElement | null>(null);
  const [waterOpen, setWaterOpen] = useState(false);
  const [livestockOpen, setLivestockOpen] = useState(false);
  const pushToast = useAppStore((state) => state.pushToast);
  const list = useApi(() => maintenanceApi.list(view), [view]);

  const refreshAll = async () => {
    await list.refetch();
    setTimelineKey((value) => value + 1);
  };

  const checkIn = async (task: MaintenanceTask) => {
    try {
      const result = await maintenanceApi.checkIn(task.id, {});
      pushToast(`打卡成功，下次到期 ${result.task.nextDueOn}`, 'success');
      await refreshAll();
    } catch (reason) {
      pushToast(reason instanceof Error ? reason.message : '打卡失败', 'error');
    }
  };

  const submit = async (data: MaintenanceInput) => {
    try {
      if (editing) {
        await maintenanceApi.update(editing.id, data);
        pushToast('任务已更新', 'success');
      } else {
        await maintenanceApi.create(data);
        pushToast('任务已新增', 'success');
      }
      setDialogOpen(false);
      await refreshAll();
    } catch (reason) {
      pushToast(reason instanceof Error ? reason.message : '保存失败', 'error');
    }
  };

  const confirmDelete = async () => {
    if (!deleting) return;
    try {
      await maintenanceApi.remove(deleting.id);
      pushToast('任务已删除', 'success');
      await refreshAll();
    } catch (reason) {
      pushToast(reason instanceof Error ? reason.message : '删除失败', 'error');
    } finally {
      setDeleting(null);
    }
  };

  return (
    <div>
      <SectionHeading
        number="04"
        title="维护中心"
        extra={
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <Button
              size="small"
              variant="contained"
              startIcon={<FlashOnIcon />}
              onClick={(event) => setQuickAnchor(event.currentTarget)}
              sx={{ minHeight: 44, background: "var(--accent)", color: "#1a150d" }}
            >
              快捷记录
            </Button>
            <Menu anchorEl={quickAnchor} open={Boolean(quickAnchor)} onClose={() => setQuickAnchor(null)} PaperProps={{ style: { background: 'var(--surface)', border: '1px solid var(--line)' } }}>
              <MenuItem onClick={() => { setQuickAnchor(null); setWaterOpen(true); }} sx={{ fontSize: 13, minHeight: 44 }}>换水 / 加水</MenuItem>
              <MenuItem onClick={() => { setQuickAnchor(null); setLivestockOpen(true); }} sx={{ fontSize: 13, minHeight: 44 }}>加鱼 / 加草 / 减鱼</MenuItem>
            </Menu>
            <Button size="small" startIcon={<AddIcon />} onClick={() => { setEditing(null); setDialogOpen(true); }} sx={{ minHeight: 44 }}>
              新增周期任务
            </Button>
          </div>
        }
      />
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: 'var(--gap-card)', marginBottom: 'var(--gap-section)' }}>
        <StatCard label="待办任务" value={list.data?.stats.pending ?? 0} unit="项" />
        <StatCard label="逾期" value={list.data?.stats.overdue ?? 0} unit="项" color="var(--danger)" />
        <StatCard label="本周已完成" value={list.data?.stats.doneThisWeek ?? 0} unit="次" color="var(--ok)" />
      </div>

      <div style={{ marginBottom: 18 }}>
        <ToggleButtonGroup
          size="small"
          exclusive
          value={view}
          onChange={(_, value: 'pending' | 'all' | null) => value && setView(value)}
        >
          <ToggleButton value="pending" sx={{ px: 2, minHeight: 44 }}>待办</ToggleButton>
          <ToggleButton value="all" sx={{ px: 2, minHeight: 44 }}>全部</ToggleButton>
        </ToggleButtonGroup>
      </div>
      <Panel style={{ marginBottom: 'var(--gap-section)' }}>
        {list.loading ? (
          <Loading lines={6} />
        ) : (
          <MaintenanceList
            items={list.data?.items ?? []}
            onCheckIn={(task) => void checkIn(task)}
            onEdit={(task) => { setEditing(task); setDialogOpen(true); }}
            onDelete={setDeleting}
          />
        )}
      </Panel>

      <SectionHeading number="05" title="动态时间线" extra={<span style={{ fontSize: 10, color: 'var(--text-3)' }}>生物 / 换水 / 维护打卡 / 读数</span>} />
      <Panel>
        <TimelineList limit={30} refreshKey={timelineKey} />
      </Panel>

      <MaintenanceFormDialog
        open={dialogOpen}
        initial={editing}
        onClose={() => setDialogOpen(false)}
        onSubmit={submit}
      />
      <WaterChangeFormDrawer open={waterOpen} onClose={() => setWaterOpen(false)} onSaved={() => void refreshAll()} tankVolumeL={60} />
      <LivestockEventFormDrawer open={livestockOpen} onClose={() => setLivestockOpen(false)} onSaved={() => void refreshAll()} />
      <ConfirmDialog
        open={deleting !== null}
        title="删除维护任务"
        description={`确认删除「${deleting?.title ?? ''}」吗？相关打卡日志也会一并删除。`}
        confirmText="确认删除"
        danger
        onConfirm={() => void confirmDelete()}
        onCancel={() => setDeleting(null)}
      />
    </div>
  );
}

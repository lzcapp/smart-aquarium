import { useState } from 'react';
import { Button, ToggleButton, ToggleButtonGroup } from '@mui/material';
import AddIcon from '@mui/icons-material/Add';
import { creaturesApi } from '@/api/creatures';
import SectionHeading from '@/components/layout/SectionHeading';
import Panel from '@/components/common/Panel';
import Loading from '@/components/common/Loading';
import ConfirmDialog from '@/components/common/ConfirmDialog';
import CreatureTable from '@/components/creature/CreatureTable';
import CreatureFormDialog from '@/components/creature/CreatureFormDialog';
import LivestockEventPanel from '@/components/livestock/LivestockEventPanel';
import { useApi } from '@/hooks/useApi';
import { useAppStore } from '@/store/useAppStore';
import type { Creature, CreatureCategory, CreatureInput } from '@/types/creature';

type Filter = 'ALL' | 'ACTIVE' | 'SICK' | 'PLANT';

/** 03 生物档案 CRUD 页。 */
export default function CreaturesPage() {
  const [filter, setFilter] = useState<Filter>('ALL');
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editing, setEditing] = useState<Creature | null>(null);
  const [defaultCategory, setDefaultCategory] = useState<CreatureCategory>('FISH');
  const [deleting, setDeleting] = useState<Creature | null>(null);
  const pushToast = useAppStore((state) => state.pushToast);

  const categoryParam = filter === 'PLANT' ? 'PLANT' : undefined;
  const statusParam = filter === 'ACTIVE' || filter === 'SICK' ? filter : undefined;
  const list = useApi(
    () => creaturesApi.list({ category: categoryParam, status: statusParam }),
    [filter]
  );

  const openCreate = (category: CreatureCategory) => {
    setEditing(null);
    setDefaultCategory(category);
    setDialogOpen(true);
  };

  const submit = async (data: CreatureInput) => {
    try {
      if (editing) {
        await creaturesApi.update(editing.id, data);
        pushToast('档案已更新', 'success');
      } else {
        await creaturesApi.create(data);
        pushToast('档案已新增', 'success');
      }
      setDialogOpen(false);
      await list.refetch();
    } catch (reason) {
      pushToast(reason instanceof Error ? reason.message : '保存失败', 'error');
    }
  };

  const confirmDelete = async () => {
    if (!deleting) return;
    try {
      await creaturesApi.remove(deleting.id);
      pushToast('档案已删除', 'success');
      await list.refetch();
    } catch (reason) {
      pushToast(reason instanceof Error ? reason.message : '删除失败', 'error');
    } finally {
      setDeleting(null);
    }
  };

  return (
    <div>
      <SectionHeading
        number="03"
        title="生物档案"
        extra={
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <Button size="small" variant="contained" startIcon={<AddIcon />} onClick={() => openCreate('FISH')}>
              添加鱼只
            </Button>
            <Button size="small" startIcon={<AddIcon />} onClick={() => openCreate('PLANT')}>
              添加水草
            </Button>
          </div>
        }
      />
      <div style={{ marginBottom: 18 }}>
        <ToggleButtonGroup
          size="small"
          value={filter}
          exclusive
          onChange={(_, value: Filter | null) => value && setFilter(value)}
        >
          {(
            [
              ['ALL', '全部'],
              ['ACTIVE', '活跃'],
              ['SICK', '生病'],
              ['PLANT', '水草'],
            ] as const
          ).map(([value, label]) => (
            <ToggleButton key={value} value={value} sx={{ px: 2 }}>
              {label}
            </ToggleButton>
          ))}
        </ToggleButtonGroup>
      </div>
      <Panel>
        {list.loading ? (
          <Loading lines={6} />
        ) : (
          <CreatureTable
            items={list.data?.items ?? []}
            stats={list.data?.stats ?? { speciesCount: 0, totalCount: 0, activeCount: 0 }}
            onEdit={(item) => { setEditing(item); setDialogOpen(true); }}
            onDelete={setDeleting}
          />
        )}
      </Panel>

      <div style={{ marginTop: 'var(--gap-section)' }}>
        <SectionHeading number="04" title="加鱼记录" extra={<span style={{ fontSize: 10, color: 'var(--text-3)' }}>累计投入 / 平均体长</span>} />
        <Panel>
          <LivestockEventPanel refreshKey={0} />
        </Panel>
      </div>

      <CreatureFormDialog
        open={dialogOpen}
        initial={editing}
        defaultCategory={defaultCategory}
        onClose={() => setDialogOpen(false)}
        onSubmit={submit}
      />
      <ConfirmDialog
        open={deleting !== null}
        title="删除生物档案"
        description={`确认删除「${deleting?.name ?? ''}」吗？该操作不可撤销。`}
        confirmText="确认删除"
        danger
        onConfirm={() => void confirmDelete()}
        onCancel={() => setDeleting(null)}
      />
    </div>
  );
}

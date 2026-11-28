import { Button, IconButton, Tooltip } from '@mui/material';
import CheckCircleOutlineIcon from '@mui/icons-material/CheckCircleOutline';
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutline';
import EditOutlinedIcon from '@mui/icons-material/EditOutlined';
import type { MaintenanceTask } from '@/types/maintenance';
import { MAINTENANCE_LABEL } from '@/types/maintenance';
import { dueLabel, formatDay } from '@/utils/date';
import { truncate } from '@/utils/format';
import EmptyState from '@/components/common/EmptyState';

interface MaintenanceListProps {
  items: MaintenanceTask[];
  onCheckIn: (item: MaintenanceTask) => void;
  onEdit: (item: MaintenanceTask) => void;
  onDelete: (item: MaintenanceTask) => void;
}

/** 维护任务列表：到期高亮与一键打卡。 */
export default function MaintenanceList({ items, onCheckIn, onEdit, onDelete }: MaintenanceListProps) {
  if (!items.length) {
    return <EmptyState text="暂无维护任务" />;
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
      {items.map((task) => {
        const overdue = task.status === 'OVERDUE';
        return (
          <div
            key={task.id}
            style={{
              border: `1px solid ${overdue ? 'rgba(196,96,78,.4)' : 'var(--line)'}`,
              borderLeft: `2px solid ${overdue ? 'var(--danger)' : 'var(--accent)'}`,
              borderRadius: 'var(--radius)',
              padding: '14px 16px',
              background: overdue ? 'rgba(196,96,78,.04)' : 'var(--surface-2)',
              display: 'flex',
              alignItems: 'center',
              gap: 14,
              flexWrap: 'wrap',
            }}
          >
            <div style={{ flex: 1, minWidth: 180 }}>
              <div style={{ fontFamily: 'var(--serif)', fontSize: 15 }}>{task.title}</div>
              <div style={{ color: 'var(--text-3)', fontSize: 11, marginTop: 4 }}>
                {MAINTENANCE_LABEL[task.type]} · 每 {task.intervalDays} 天 · 上次 {formatDay(task.lastDoneOn)}
                {task.note ? ` · ${truncate(task.note, 20)}` : ''}
              </div>
            </div>
            <div style={{ textAlign: 'right' }}>
              <div className="tnum" style={{ fontSize: 12, color: overdue ? 'var(--danger)' : 'var(--text-2)' }}>
                {dueLabel(task.nextDueOn)}
              </div>
              <div style={{ fontSize: 10, color: 'var(--text-3)' }}>{formatDay(task.nextDueOn)}</div>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
              <Button size="small" variant="contained" startIcon={<CheckCircleOutlineIcon />} onClick={() => onCheckIn(task)}>
                打卡
              </Button>
              <Tooltip title="编辑">
                <IconButton size="small" onClick={() => onEdit(task)} aria-label="编辑任务">
                  <EditOutlinedIcon fontSize="small" />
                </IconButton>
              </Tooltip>
              <Tooltip title="删除">
                <IconButton size="small" color="error" onClick={() => onDelete(task)} aria-label="删除任务">
                  <DeleteOutlineIcon fontSize="small" />
                </IconButton>
              </Tooltip>
            </div>
          </div>
        );
      })}
    </div>
  );
}

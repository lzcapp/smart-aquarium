import { useNavigate } from 'react-router-dom';
import type { MaintenanceTask } from '@/types/maintenance';
import { dueLabel, formatDay } from '@/utils/date';
import StatusDot from '@/components/common/StatusDot';

interface TodayTasksProps {
  tasks: MaintenanceTask[];
  onCheckIn?: (task: MaintenanceTask) => void;
}

/** 仪表盘右栏「今日待办」聚合组件。 */
export default function TodayTasks({ tasks, onCheckIn }: TodayTasksProps) {
  const navigate = useNavigate();

  return (
    <div>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 12 }}>
        <span style={{ fontSize: 10, letterSpacing: 2, color: 'var(--text-3)' }}>TODAY / 待办</span>
        <span className="tnum" style={{ fontSize: 11, color: tasks.length ? 'var(--accent)' : 'var(--text-3)' }}>
          {tasks.length} 项
        </span>
      </div>
      {tasks.length === 0 ? (
        <div style={{ color: 'var(--text-3)', fontSize: 12, padding: '18px 0' }}>今日没有待办事项</div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          {tasks.slice(0, 6).map((task) => {
            const overdue = task.status === 'OVERDUE';
            return (
              <div
                key={task.id}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 10,
                  padding: '9px 0',
                  borderBottom: '1px solid var(--line)',
                }}
              >
                <StatusDot state={overdue ? 'UNAVAILABLE' : 'DEGRADED'} />
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ fontSize: 12, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                    {task.title}
                  </div>
                  <div style={{ fontSize: 10, color: 'var(--text-3)' }}>
                    {formatDay(task.nextDueOn)} · {dueLabel(task.nextDueOn)}
                  </div>
                </div>
                {onCheckIn ? (
                  <button
                    type="button"
                    onClick={() => onCheckIn(task)}
                    style={{
                      background: 'transparent',
                      border: '1px solid rgba(200,164,92,.35)',
                      color: 'var(--accent)',
                      borderRadius: 'var(--radius)',
                      fontSize: 10,
                      padding: '3px 8px',
                      cursor: 'pointer',
                    }}
                  >
                    打卡
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={() => navigate('/maintenance')}
                    style={{
                      background: 'transparent',
                      border: '1px solid var(--line)',
                      color: 'var(--text-3)',
                      borderRadius: 'var(--radius)',
                      fontSize: 10,
                      padding: '3px 8px',
                      cursor: 'pointer',
                    }}
                  >
                    查看
                  </button>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

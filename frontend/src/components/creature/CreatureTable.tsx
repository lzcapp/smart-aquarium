import { Button, IconButton, Tooltip } from '@mui/material';
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutline';
import EditOutlinedIcon from '@mui/icons-material/EditOutlined';
import { useMediaQuery } from '@/hooks/useMediaQuery';
import type { Creature, CreatureStats } from '@/types/creature';
import { CATEGORY_LABEL, STATUS_LABEL } from '@/types/creature';
import { formatPrice } from '@/utils/format';
import { formatDay } from '@/utils/date';
import EmptyState from '@/components/common/EmptyState';

interface CreatureTableProps {
  items: Creature[];
  stats: CreatureStats;
  onEdit: (item: Creature) => void;
  onDelete: (item: Creature) => void;
}

/** 生物档案表格与顶部统计条。 */
export default function CreatureTable({ items, stats, onEdit, onDelete }: CreatureTableProps) {
  const { isMobile } = useMediaQuery();
  const groups: Array<{ key: string; label: string; rows: Creature[] }> = [
    { key: 'FISH', label: '鱼类', rows: items.filter((item) => item.category === 'FISH') },
    {
      key: 'OTHER',
      label: '水草与其他',
      rows: items.filter((item) => item.category !== 'FISH'),
    },
  ];

  return (
    <div>
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))',
          gap: 12,
          marginBottom: 22,
        }}
      >
        {[
          ['品种数', stats.speciesCount],
          ['总尾数', stats.totalCount],
          ['活跃', stats.activeCount],
        ].map(([label, value]) => (
          <div key={String(label)} style={{ border: '1px solid var(--line)', borderRadius: 'var(--radius)', padding: '14px 18px', background: 'var(--surface-2)' }}>
            <div style={{ fontSize: 11, color: 'var(--text-3)', letterSpacing: 1 }}>{label}</div>
            <div className="tnum" style={{ fontFamily: 'var(--serif)', fontSize: 26, marginTop: 6 }}>
              {value}
            </div>
          </div>
        ))}
      </div>

      {items.length === 0 ? (
        <EmptyState text="还没有生物档案，点击右上角添加" />
      ) : (
        groups.map(
          (group) =>
            group.rows.length > 0 && (
              <div key={group.key} style={{ marginBottom: 26 }}>
                <div style={{ fontSize: 11, color: 'var(--accent)', letterSpacing: 2, marginBottom: 8 }}>
                  {group.label} / {group.rows.length}
                </div>
                {isMobile ? (
                  /* <768px：卡片式列表，关键字段与操作按钮都在卡片内 */
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                    {group.rows.map((item) => (
                      <div
                        key={item.id}
                        style={{
                          border: '1px solid var(--line)',
                          borderRadius: 'var(--radius)',
                          padding: '14px 16px',
                          background: 'var(--surface-2)',
                        }}
                      >
                        <div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', gap: 8 }}>
                          <span style={{ fontFamily: 'var(--serif)', fontSize: 17 }}>{item.name}</span>
                          <span
                            style={{
                              color: item.status === 'ACTIVE' ? 'var(--ok)' : 'var(--text-2)',
                              fontSize: 14,
                            }}
                          >
                            {STATUS_LABEL[item.status]}
                          </span>
                        </div>
                        <div style={{ marginTop: 8, color: 'var(--text-2)' }}>
                          {CATEGORY_LABEL[item.category]} · <span className="tnum">{item.count}</span> 只 ·{' '}
                          <span className="tnum">{formatDay(item.addedOn)}</span> 入缸
                        </div>
                        <div style={{ marginTop: 4, color: 'var(--text-3)' }}>
                          {item.note || '无备注'} · {formatPrice(item.unitPrice)}
                        </div>
                        <div style={{ display: 'flex', gap: 8, marginTop: 12, borderTop: '1px solid var(--line)', paddingTop: 8 }}>
                          <Button size="small" variant="outlined" fullWidth onClick={() => onEdit(item)}>
                            编辑
                          </Button>
                          <Button size="small" color="error" variant="outlined" fullWidth onClick={() => onDelete(item)}>
                            删除
                          </Button>
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div style={{ border: '1px solid var(--line)', borderRadius: 'var(--radius)', overflowX: 'auto' }}>
                    <table style={{ width: '100%', borderCollapse: 'collapse', minWidth: 620, fontSize: 12 }}>
                      <thead>
                        <tr style={{ color: 'var(--text-3)', borderBottom: '1px solid var(--line)', textAlign: 'left' }}>
                          <th style={{ padding: '10px 14px', fontWeight: 400 }}>品种</th>
                          <th style={{ padding: '10px 14px', fontWeight: 400 }}>分类</th>
                          <th style={{ padding: '10px 14px', fontWeight: 400 }}>数量</th>
                          <th style={{ padding: '10px 14px', fontWeight: 400 }}>状态</th>
                          <th style={{ padding: '10px 14px', fontWeight: 400 }}>入缸日期</th>
                          <th style={{ padding: '10px 14px', fontWeight: 400 }}>备注</th>
                          <th style={{ padding: '10px 14px', fontWeight: 400 }}>单价</th>
                          <th style={{ padding: '10px 14px', fontWeight: 400, textAlign: 'right' }}>操作</th>
                        </tr>
                      </thead>
                      <tbody>
                        {group.rows.map((item) => (
                          <tr key={item.id} style={{ borderBottom: '1px solid var(--line)' }}>
                            <td style={{ padding: '12px 14px', fontFamily: 'var(--serif)', fontSize: 14 }}>{item.name}</td>
                            <td style={{ padding: '12px 14px', color: 'var(--text-2)' }}>{CATEGORY_LABEL[item.category]}</td>
                            <td className="tnum" style={{ padding: '12px 14px' }}>{item.count}</td>
                            <td style={{ padding: '12px 14px' }}>
                              <span
                                style={{
                                  padding: '2px 8px',
                                  borderRadius: 'var(--radius)',
                                  border: `1px solid ${item.status === 'ACTIVE' ? 'rgba(127,168,143,.4)' : 'var(--line)'}`,
                                  color: item.status === 'ACTIVE' ? 'var(--ok)' : 'var(--text-2)',
                                  fontSize: 11,
                                }}
                              >
                                {STATUS_LABEL[item.status]}
                              </span>
                            </td>
                            <td className="tnum" style={{ padding: '12px 14px', color: 'var(--text-2)' }}>{formatDay(item.addedOn)}</td>
                            <td style={{ padding: '12px 14px', color: 'var(--text-3)', maxWidth: 180 }}>{item.note || '—'}</td>
                            <td className="tnum" style={{ padding: '12px 14px', color: 'var(--text-2)' }}>{formatPrice(item.unitPrice)}</td>
                            <td style={{ padding: '8px 14px', textAlign: 'right', whiteSpace: 'nowrap' }}>
                              <Tooltip title="编辑">
                                <IconButton size="small" onClick={() => onEdit(item)} aria-label="编辑">
                                  <EditOutlinedIcon fontSize="small" />
                                </IconButton>
                              </Tooltip>
                              <Tooltip title="删除">
                                <IconButton size="small" color="error" onClick={() => onDelete(item)} aria-label="删除">
                                  <DeleteOutlineIcon fontSize="small" />
                                </IconButton>
                              </Tooltip>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            )
        )
      )}
      {items.length > 0 && (
        <div style={{ color: 'var(--text-3)', fontSize: 11 }}>
          共 {items.length} 条档案 · 数据保存在本地 SQLite
        </div>
      )}
    </div>
  );
}

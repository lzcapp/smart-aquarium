import { useNavigate } from 'react-router-dom';
import { useMediaQuery } from '@/hooks/useMediaQuery';
import { useAppStore } from '@/store/useAppStore';
import { SOURCE_KIND_LABEL } from '@/types/datasource';

/** 常驻顶栏的来源徽标：仿真暖金边框 / 真实低饱和绿。 */
export default function SourceBadge() {
  const navigate = useNavigate();
  const { isMobile } = useMediaQuery();
  const status = useAppStore((state) => state.sourceStatus);

  if (!status) {
    return (
      <span
        style={{
          padding: '5px 12px',
          border: '1px solid var(--line)',
          borderRadius: 'var(--radius)',
          fontSize: 11,
          color: 'var(--text-3)',
        }}
      >
        正在检测数据源…
      </span>
    );
  }

  const simulation = status.isSimulation;
  const label = isMobile
    ? simulation
      ? '演示模式'
      : SOURCE_KIND_LABEL[status.activeSource] ?? '实时'
    : simulation
      ? '演示模式 · 仿真数据'
      : `${SOURCE_KIND_LABEL[status.activeSource] ?? '实时数据'} · 实时`;

  return (
    <button
      type="button"
      onClick={() => navigate('/datasource')}
      title={status.degradedReason ?? '点击查看数据源设置'}
      style={{
        padding: '5px 12px',
        border: `1px solid ${simulation ? 'rgba(200,164,92,.55)' : 'rgba(127,168,143,.5)'}`,
        borderRadius: 'var(--radius)',
        color: simulation ? 'var(--accent)' : 'var(--ok)',
        background: simulation ? 'rgba(200,164,92,.06)' : 'rgba(127,168,143,.06)',
        fontSize: 11,
        letterSpacing: 0.5,
        cursor: 'pointer',
        whiteSpace: 'nowrap',
      }}
    >
      {isMobile && (
        <span
          aria-hidden
          style={{
            display: 'inline-block',
            width: 6,
            height: 6,
            borderRadius: '50%',
            background: simulation ? 'var(--accent)' : 'var(--ok)',
            marginRight: 6,
            verticalAlign: 'middle',
          }}
        />
      )}
      {label}
    </button>
  );
}

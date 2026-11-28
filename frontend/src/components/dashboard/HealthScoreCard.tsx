/** 养缸健康分卡：大字号分数 + 评级 + SVG 环图（暖金，无发光）+ 明细。 */
import { useState } from 'react';
import Panel from '@/components/common/Panel';
import Loading from '@/components/common/Loading';
import { useApi } from '@/hooks/useApi';
import { useMediaQuery } from '@/hooks/useMediaQuery';
import healthScoreApi, { type HealthScore } from '@/api/healthScore';

const GRADE_COLOR: Record<string, string> = {
  优: 'var(--ok)',
  良: 'var(--accent)',
  注意: 'var(--warn)',
  告急: 'var(--danger)',
};

const SOURCE_TEXT: Record<string, string> = {
  REAL: '基于真实/手动数据',
  PARTIAL: '部分指标缺真实数据',
  NO_DATA: '暂无真实数据，录入后可评估',
};

interface RingProps {
  score: number;
  grade: string;
  size: number;
}

/** 纯 SVG 环图：stroke-dasharray 控制进度，圆角端点，无渐变/发光。 */
function ScoreRing({ score, grade, size }: RingProps) {
  const stroke = 8;
  const radius = (size - stroke) / 2;
  const circumference = 2 * Math.PI * radius;
  const ratio = Math.max(0, Math.min(1, score / 100));
  const offset = circumference * (1 - ratio);
  const color = GRADE_COLOR[grade] ?? 'var(--accent)';
  return (
    <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} role="img" aria-label={`健康分 ${score}`}>
      <circle cx={size / 2} cy={size / 2} r={radius} fill="none" stroke="var(--line)" strokeWidth={stroke} />
      <circle
        cx={size / 2}
        cy={size / 2}
        r={radius}
        fill="none"
        stroke={color}
        strokeWidth={stroke}
        strokeLinecap="round"
        strokeDasharray={circumference}
        strokeDashoffset={offset}
        transform={`rotate(-90 ${size / 2} ${size / 2})`}
        style={{ transition: 'stroke-dashoffset .5s ease' }}
      />
      <text
        x="50%"
        y="46%"
        textAnchor="middle"
        dominantBaseline="middle"
        className="tnum"
        style={{ fontFamily: 'var(--serif)', fontSize: size * 0.28, fill: 'var(--text)' }}
      >
        {Math.round(score)}
      </text>
      <text
        x="50%"
        y="64%"
        textAnchor="middle"
        dominantBaseline="middle"
        style={{ fontSize: size * 0.1, fill: color, letterSpacing: 1 }}
      >
        {grade}
      </text>
    </svg>
  );
}

export default function HealthScoreCard() {
  const { isMobile } = useMediaQuery();
  const score = useApi<HealthScore>(() => healthScoreApi.get(), []);
  const [expanded, setExpanded] = useState(false);

  if (score.loading) {
    return (
      <Panel style={{ marginBottom: 'var(--gap-card)' }}>
        <Loading lines={3} />
      </Panel>
    );
  }

  if (!score.data) {
    return (
      <Panel style={{ marginBottom: 'var(--gap-card)' }}>
        <div style={{ color: 'var(--text-3)', fontSize: 12 }}>健康分暂不可用</div>
      </Panel>
    );
  }

  const data = score.data;
  const ringSize = isMobile ? 96 : 128;

  return (
    <Panel style={{ marginBottom: 'var(--gap-card)' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: isMobile ? 16 : 28, flexWrap: 'wrap' }}>
        <ScoreRing score={data.score} grade={data.grade} size={ringSize} />
        <div style={{ flex: 1, minWidth: 160 }}>
          <div style={{ fontSize: 10, letterSpacing: 2, color: 'var(--text-3)' }}>HEALTH / 养缸健康分</div>
          <div style={{ display: 'flex', alignItems: 'baseline', gap: 10, marginTop: 6 }}>
            <span className="tnum" style={{ fontFamily: 'var(--serif)', fontSize: 40, lineHeight: 1, color: GRADE_COLOR[data.grade] ?? 'var(--accent)' }}>
              {Math.round(data.score)}
            </span>
            <span style={{ fontSize: 16, color: 'var(--text-2)' }}>{data.grade}</span>
          </div>
          <div style={{ fontSize: 11, color: 'var(--text-3)', marginTop: 8 }}>{SOURCE_TEXT[data.source] ?? ''}</div>
          <button
            type="button"
            onClick={() => setExpanded((value) => !value)}
            style={{
              marginTop: 10,
              minHeight: 44,
              padding: '0 14px',
              background: 'transparent',
              border: '1px solid var(--line)',
              borderRadius: 'var(--radius)',
              color: 'var(--text-2)',
              fontSize: 12,
              cursor: 'pointer',
            }}
          >
            {expanded ? '收起明细' : '查看明细'}
          </button>
        </div>
      </div>

      {expanded && (
        <div style={{ marginTop: 18, borderTop: '1px solid var(--line)', paddingTop: 14, display: 'grid', gap: 10 }}>
          {data.components.map((item) => (
            <div key={item.code} style={{ display: 'flex', alignItems: 'baseline', gap: 12 }}>
              <span style={{ minWidth: 74, fontSize: 13 }}>{item.label}</span>
              <span className="tnum" style={{ minWidth: 64, fontSize: 13, color: 'var(--accent)' }}>
                {item.score.toFixed(1)}/{item.maxScore}
              </span>
              <span style={{ flex: 1, fontSize: 11, color: 'var(--text-3)' }}>{item.reason}</span>
            </div>
          ))}
        </div>
      )}
    </Panel>
  );
}

/** 07 周报页。 */
import SectionHeading from '@/components/layout/SectionHeading';
import WeeklyReport from '@/components/report/WeeklyReport';

export default function ReportsPage() {
  return (
    <div>
      <SectionHeading number="07" title="每周报告" extra={<span style={{ fontSize: 10, color: 'var(--text-3)' }}>按自然周聚合 · 排除仿真数据</span>} />
      <WeeklyReport />
    </div>
  );
}

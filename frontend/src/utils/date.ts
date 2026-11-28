/** dayjs 日期格式化与自然日边界。 */
import dayjs from 'dayjs';
import 'dayjs/locale/zh-cn';

dayjs.locale('zh-cn');

/** ISO8601 UTC → 本地友好时间。 */
export function formatDateTime(value: string | null | undefined, withSeconds = false): string {
  if (!value) return '—';
  return dayjs(value).format(withSeconds ? 'YYYY-MM-DD HH:mm:ss' : 'MM-DD HH:mm');
}

/** YYYY-MM-DD → 中文短日期。 */
export function formatDay(value: string | null | undefined): string {
  if (!value) return '—';
  return dayjs(value).format('M月D日');
}

/** 今日 YYYY-MM-DD。 */
export function today(): string {
  return dayjs().format('YYYY-MM-DD');
}

/** 自然日偏移。 */
export function shiftDay(value: string, days: number): string {
  return dayjs(value).add(days, 'day').format('YYYY-MM-DD');
}

/** 距离今天的天数（正数表示已逾期）。 */
export function daysUntil(value: string): number {
  return dayjs(value).startOf('day').diff(dayjs().startOf('day'), 'day');
}

/** 相对日期文案。 */
export function dueLabel(value: string): string {
  const delta = daysUntil(value);
  if (delta < 0) return `逾期 ${Math.abs(delta)} 天`;
  if (delta === 0) return '今天到期';
  return `${delta} 天后`;
}

/** 图表 X 轴标签。 */
export function chartTick(value: string): string {
  return dayjs(value).format('MM/DD');
}

export { dayjs };

/** 数值与来源文案格式化。 */
import { QUALITY_LABEL, SOURCE_LABEL, type DataQuality, type SourceKind } from '@/types/reading';

/** 按精度格式化数值，空值显示占位符。 */
export function formatNumber(value: number | null | undefined, digits = 1, fallback = '—'): string {
  if (value === null || value === undefined || Number.isNaN(value)) return fallback;
  return value.toFixed(digits);
}

/** 带单位格式化。 */
export function formatWithUnit(value: number | null | undefined, unit: string, digits = 1): string {
  const text = formatNumber(value, digits);
  return text === '—' ? text : `${text}${unit ? ` ${unit}` : ''}`;
}

/** 来源标签。 */
export function sourceLabel(source: SourceKind | undefined): string {
  return source ? SOURCE_LABEL[source] : '未知来源';
}

/** 质量标签。 */
export function qualityLabel(quality: DataQuality | undefined): string {
  return quality ? QUALITY_LABEL[quality] : '';
}

/** 金额格式化。 */
export function formatPrice(value: number | null | undefined): string {
  return value === null || value === undefined ? '—' : `¥${value.toFixed(2)}`;
}

/** 截断文本。 */
export function truncate(text: string | null | undefined, length = 24): string {
  if (!text) return '';
  return text.length > length ? `${text.slice(0, length)}…` : text;
}

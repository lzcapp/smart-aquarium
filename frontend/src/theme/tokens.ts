/** Design Token 的 TS 版本，供 Recharts 与 MUI 主题引用（与 index.css :root 同源）。 */
export const tokens = {
  bg: '#0E1116',
  surface: '#151A21',
  surface2: '#1C222B',
  text: '#E8E6DF',
  text2: '#A8A79F',
  text3: '#6E727B',
  accent: '#C8A45C',
  line: 'rgba(255,255,255,.08)',
  temp: '#D98E5B',
  ph: '#7FA8C9',
  tds: '#8FBF9F',
  ok: '#7FA88F',
  warn: '#D9A441',
  danger: '#C4604E',
  radius: '5px',
  gapCard: '18px',
  gapSection: '40px',
  serif: "'Noto Serif SC','Songti SC',Georgia,serif",
  sans: "'Inter','PingFang SC',system-ui,sans-serif",
} as const;

export type TokenKey = keyof typeof tokens;

export default tokens;

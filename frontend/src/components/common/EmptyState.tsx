/** 空数据占位。 */
export default function EmptyState({ text = '暂无数据' }: { text?: string }) {
  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        gap: 8,
        minHeight: 140,
        color: 'var(--text-3)',
        fontSize: 12,
      }}
    >
      <span style={{ fontFamily: 'var(--serif)', fontSize: 26, color: 'var(--line)' }}>◌</span>
      <span>{text}</span>
    </div>
  );
}

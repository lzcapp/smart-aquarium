/** 细线骨架屏。 */
export default function Loading({ lines = 3 }: { lines?: number }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10, padding: 8 }}>
      {Array.from({ length: lines }).map((_, index) => (
        <div
          key={index}
          style={{
            height: 10,
            borderRadius: 2,
            background: 'linear-gradient(90deg, var(--surface-2), rgba(255,255,255,.06), var(--surface-2))',
            backgroundSize: '200% 100%',
            opacity: 0.7 - index * 0.12,
          }}
        />
      ))}
    </div>
  );
}

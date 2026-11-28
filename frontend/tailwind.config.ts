import type { Config } from 'tailwindcss';

/** Design Token 到 Tailwind 的映射，值与 index.css :root 同源。 */
const config: Config = {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        bg: 'var(--bg)',
        surface: 'var(--surface)',
        'surface-2': 'var(--surface-2)',
        text: 'var(--text)',
        'text-2': 'var(--text-2)',
        'text-3': 'var(--text-3)',
        accent: 'var(--accent)',
        line: 'var(--line)',
        temp: 'var(--temp)',
        ph: 'var(--ph)',
        tds: 'var(--tds)',
        ok: 'var(--ok)',
        warn: 'var(--warn)',
        danger: 'var(--danger)',
      },
      borderRadius: {
        editorial: 'var(--radius)',
      },
      fontFamily: {
        serif: ['Noto Serif SC', 'Songti SC', 'Georgia', 'serif'],
        sans: ['Inter', 'PingFang SC', 'system-ui', 'sans-serif'],
      },
      spacing: {
        card: 'var(--gap-card)',
        section: 'var(--gap-section)',
      },
    },
  },
  plugins: [],
};

export default config;

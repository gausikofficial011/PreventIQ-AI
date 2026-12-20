/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        pq: {
          bg: '#080D18',
          bg2: '#101827',
          surface: '#151F31',
          elevated: '#1B2940',
          cyan: '#00D5FF',
          teal: '#00E0B8',
          blue: '#3578FF',
          violet: '#7C5CFF',
          success: '#23C98A',
          warning: '#FFB547',
          critical: '#FF5268',
          text: '#F4F7FC',
          muted: '#9AAAC0',
          border: '#27354A',
        },
      },
      fontFamily: {
        sans: ['Inter', 'Plus Jakarta Sans', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
      boxShadow: {
        glow: '0 0 28px -8px rgba(0, 213, 255, 0.35)',
        'glow-teal': '0 0 28px -8px rgba(0, 224, 184, 0.3)',
        card: '0 10px 30px -15px rgba(0, 0, 0, 0.6)',
      },
    },
  },
  plugins: [],
};

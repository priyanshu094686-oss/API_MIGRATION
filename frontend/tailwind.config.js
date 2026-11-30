/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        surface: {
          950: '#090b10',
          900: '#0f131a',
          800: '#161b24',
          700: '#1f2633',
        },
      },
    },
  },
  plugins: [],
}

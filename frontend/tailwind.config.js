/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        surface: {
          950: '#161215',
          900: '#1e181d',
          800: '#292128',
          700: '#392e37',
        },
        ivory: {
          100: '#f4ede4',
          200: '#e2d7cb',
          300: '#c9beb4',
          400: '#a4968b',
          500: '#7f7167',
        },
        terracotta: {
          400: '#e88b72',
          500: '#e07a5f',
          600: '#c96248',
        },
        sage: {
          300: '#84d2a7',
          400: '#52b788',
          500: '#40916c',
          600: '#2d6a4f',
        },
        ochre: {
          300: '#f1cc8f',
          400: '#e9b872',
          500: '#d49a4c',
        },
        coral: {
          300: '#f09497',
          400: '#e56b6f',
          500: '#cf4d52',
          600: '#b33b40',
        },
      },
    },
  },
  plugins: [],
}

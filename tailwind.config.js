/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./src/templates/**/*.html",
    "./src/static/js/**/*.js",
  ],
  theme: {
    extend: {
      colors: {
        brand: {
          green: {
            light: '#EAF6EC',
            DEFAULT: '#006B3C', // Emerald green
            dark: '#003D25',
            accent: '#00532E',
          },
          orange: {
            light: '#FEF3C7',
            DEFAULT: '#A84804', // Amber orange
            dark: '#943700',
            accent: '#B45309',
          },
          white: '#FFFFFF',
          slate: '#F5F5F7',
          dark: '#0F172A',
        }
      },
      fontFamily: {
        sans: ['system-ui', 'sans-serif'],
      }
    },
  },
  plugins: [],
}

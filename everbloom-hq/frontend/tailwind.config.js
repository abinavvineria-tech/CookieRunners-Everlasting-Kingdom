/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        everbloom: {
          dark: "#0b1021",      // deep dark background
          "dark-soft": "#131a33",
          "royal-blue": "#3b5bff",
          "royal-blue-dark": "#2a42d9",
          gold: "#d4a017",
          "gold-soft": "#e8c95a",
          white: "#ffffff",
          botanical: "#6ab04c",
          "botanical-dark": "#4a7c59",
          ink: "#0f172a",
        },
        // top-level so bare utilities (bg-royal-blue, selection:bg-royal-blue,
        // bg-dark-soft, bg-gold, text-botanical, ...) resolve in index.css
        "royal-blue": "#3b5bff",
        "royal-blue-dark": "#2a42d9",
        "dark-soft": "#131a33",
        gold: "#d4a017",
        "gold-soft": "#e8c95a",
        botanical: "#6ab04c",
        ink: "#0f172a",
      },
      fontFamily: {
        sans: ["system-ui", "-apple-system", "BlinkMacSystemFont", "Segoe UI", "Roboto", "sans-serif"],
      },
      borderRadius: {
        xl: "12px",
        "2xl": "16px",
      },
      boxShadow: {
        "glow": "0 0 24px rgba(59, 91, 255, 0.12)",
        "gold-glow": "0 0 20px rgba(212, 160, 23, 0.15)",
      },
    },
  },
  plugins: [],
}

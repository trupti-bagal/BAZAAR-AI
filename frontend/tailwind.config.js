/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#f6f8f7",
        surface: "#ffffff",
        ink: "#102a24",
        muted: "#64748b",
        line: "#e3e9e6",
        brand: {
          50: "#eefbf5",
          100: "#d6f5e6",
          200: "#adeacf",
          300: "#78d9b1",
          400: "#43c090",
          500: "#1ea674",
          600: "#12855d",
          700: "#0f6a4b",
          800: "#10533d",
          900: "#0e4533",
        },
        gold: {
          50: "#fff9e8",
          100: "#fff0c4",
          400: "#f6bd4a",
          500: "#ec9f21",
          600: "#c77d12",
        },
      },
      fontFamily: {
        sans: ["Inter", "Segoe UI", "system-ui", "sans-serif"],
      },
      boxShadow: {
        card: "0 1px 2px rgba(16, 42, 36, 0.04), 0 10px 30px -20px rgba(16, 42, 36, 0.35)",
        lift: "0 20px 45px -25px rgba(16, 42, 36, 0.55)",
      },
      borderRadius: {
        xl: "0.9rem",
        "2xl": "1.25rem",
        "3xl": "1.75rem",
      },
    },
  },
  plugins: [],
};

/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        // Soft, slightly muted matte palette (no harsh pure white)
        canvas: "#e9ebef",
        surface: "#f4f5f7",
        "surface-soft": "#eceef2",
        "surface-raised": "#f7f8fa",
        sidebar: "#e2e5ea",
        white: "#f4f5f7",
        zinc: {
          50: "#eef0f3",
          100: "#e5e8ed",
          200: "#d4d8e0",
          300: "#bec4cf",
          400: "#858d99",
          500: "#5e6673",
          600: "#49505b",
          700: "#363c45",
          800: "#282d35",
          900: "#20242b",
          950: "#171a20",
        },
        navy: {
          50: "#eef0f3",
          100: "#e0e3e9",
          200: "#cbd0d8",
          300: "#9ca3b0",
          400: "#6a7280",
          500: "#525965",
          600: "#3e444f",
          700: "#2e333c",
          800: "#262a32",
          900: "#22262e",
          950: "#171a20",
        },
        brand: {
          50: "#edf1f8",
          100: "#dbe3f2",
          200: "#bccbe6",
          300: "#94add6",
          400: "#6889c2",
          500: "#4b71b8",
          600: "#3b62b0",
          700: "#2f5094",
          800: "#28437a",
          900: "#223763",
        },
      },
      fontFamily: {
        sans: [
          "Inter",
          "system-ui",
          "-apple-system",
          "BlinkMacSystemFont",
          '"Segoe UI"',
          "sans-serif",
        ],
      },
      boxShadow: {
        card: "0 1px 2px 0 rgba(23, 26, 32, 0.04)",
        "card-hover": "0 4px 12px -2px rgba(23, 26, 32, 0.07)",
      },
      keyframes: {
        "fade-up": {
          "0%": { opacity: "0", transform: "translateY(8px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        "fade-in": {
          "0%": { opacity: "0" },
          "100%": { opacity: "1" },
        },
      },
      animation: {
        "fade-up": "fade-up 360ms cubic-bezier(0.22, 1, 0.36, 1) both",
        "fade-in": "fade-in 260ms ease-out both",
      },
    },
  },
  plugins: [],
};

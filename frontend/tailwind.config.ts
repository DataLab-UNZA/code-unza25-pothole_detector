import type { Config } from "tailwindcss";
const config: Config = {
  content: ["./src/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        // semantic names kept from v2.0 so all pages restyle together
        ink: "#0f172a", paper: "#f8fafc", parchment: "#f1f5f9", rust: "#ea580c",
        muted: "#64748b", rule: "#e2e8f0", panel: "#ffffff", brand: "#0f766e",
      },
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "Segoe UI", "Roboto", "Ubuntu", "Helvetica Neue", "Arial", "sans-serif"],
        serif: ["Inter", "ui-sans-serif", "system-ui", "Segoe UI", "Roboto", "Ubuntu", "sans-serif"],
      },
      boxShadow: { card: "0 1px 2px rgba(15,23,42,.06), 0 1px 3px rgba(15,23,42,.08)" },
    },
  },
  plugins: [],
};
export default config;

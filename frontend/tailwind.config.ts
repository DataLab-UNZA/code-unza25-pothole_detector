import type { Config } from "tailwindcss";
const config: Config = {
  content: ["./src/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        // semantic names kept from v2.0 so all pages restyle together
        // DataLab Research Group palette (datalab.unza.zm); "rust" is now the indigo accent
        ink: "#1A1D2E", paper: "#F7F8FC", parchment: "#EEF0FA", rust: "#3B3FB0", accent: "#3B3FB0", "accent-dark": "#2A2D85",
        muted: "#5A5F78", rule: "#E4E6EF", panel: "#ffffff", brand: "#0f766e", night: "#12142B",
      },
      fontFamily: {
        sans: ["Roboto", "ui-sans-serif", "system-ui", "Segoe UI", "Roboto", "Ubuntu", "Helvetica Neue", "Arial", "sans-serif"],
        serif: ["Montserrat", "Helvetica Neue", "Arial", "sans-serif"],
        display: ["Montserrat", "Helvetica Neue", "Arial", "sans-serif"],
      },
      boxShadow: { card: "0 1px 2px rgba(18,20,43,.05), 0 2px 6px rgba(18,20,43,.06)" },
    },
  },
  plugins: [],
};
export default config;

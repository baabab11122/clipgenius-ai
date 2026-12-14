import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
    "./lib/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        ink: "#07070B",
        panel: "#111118",
        "panel-soft": "#16161F",
        stroke: "#232331",
        accent: "#8B5CF6",
        "accent-blue": "#38BDF8",
        muted: "#8B8FA3",
      },
      boxShadow: {
        glow: "0 20px 80px -30px rgba(139,92,246,0.55)",
        "glow-blue": "0 0 40px -10px rgba(56,189,248,0.35)",
      },
      fontFamily: {
        sans: [
          "Inter",
          "ui-sans-serif",
          "system-ui",
          "-apple-system",
          "Segoe UI",
          "Roboto",
          "Helvetica Neue",
          "Arial",
          "sans-serif",
        ],
      },
    },
  },
  plugins: [],
};

export default config;

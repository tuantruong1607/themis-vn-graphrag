import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: ["class"],
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        background: "#F8FAFC",
        foreground: "#0F172A",
        navy: {
          DEFAULT: "#062B63",
          dark: "#031B40",
          light: "#0D3E85",
        },
        surface: {
          DEFAULT: "#FFFFFF",
          hover: "#F0F6FF",
          elevated: "#FFFFFF",
        },
        border: {
          subtle: "#E2E8F0",
          highlight: "#CBD5E1",
          blue: "#DCE8FF",
        },
        accent: {
          DEFAULT: "#0062FF",
          hover: "#0052CC",
          muted: "rgba(0, 98, 255, 0.08)",
          foreground: "#0062FF",
        },
        muted: {
          DEFAULT: "#64748B",
          foreground: "#475569",
        },
      },
      fontFamily: {
        sans: [
          "Inter",
          "-apple-system",
          "BlinkMacSystemFont",
          "'Segoe UI'",
          "Roboto",
          "'Helvetica Neue'",
          "sans-serif",
        ],
        mono: [
          "ui-monospace",
          "SFMono-Regular",
          "Menlo",
          "Monaco",
          "Consolas",
          "monospace",
        ],
      },
    },
  },
  plugins: [],
};

export default config;

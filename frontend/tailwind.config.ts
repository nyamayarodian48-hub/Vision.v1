import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        cream: "#FAF6F2",
        ink: "#1A333A",
        mint: "#5ED4C4",
        paper: "#FFFFFF",
        sand: "#E4EDEC",
        muted: "#5A6F74",
      },
      fontFamily: {
        sans: ["var(--font-outfit)", "system-ui", "sans-serif"],
      },
      borderRadius: {
        pill: "14px",
      },
    },
  },
  plugins: [],
};

export default config;

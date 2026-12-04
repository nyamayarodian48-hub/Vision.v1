import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        canvas: "var(--canvas)",
        fg: "var(--fg)",
        subtle: "var(--subtle)",
        bar: "var(--bar)",
        line: "var(--line)",
        btn: "var(--btn)",
        again: "var(--again)",
        hard: "var(--hard)",
        good: "var(--good)",
        unsure: "var(--unsure)",
      },
      fontFamily: {
        sans: ["-apple-system", "BlinkMacSystemFont", "system-ui", "Helvetica Neue", "sans-serif"],
      },
    },
  },
  plugins: [],
};

export default config;

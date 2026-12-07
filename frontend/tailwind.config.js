/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#E9E4FF",
        shell: "#141414",
        panel: "#1F1F1F",
        accent: "#6C5CE7",
        accentSoft: "#EFEAFF",
        mint: "#14B8A6",
        danger: "#FF5E57",
      },
      boxShadow: {
        soft: "0 10px 30px rgba(20,20,20,0.08)",
      },
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};

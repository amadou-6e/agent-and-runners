const { fontFamily } = require("tailwindcss/defaultTheme");

module.exports = {
  content: ["./index.html", "./shell/**/*.{tsx,ts}", "./traces/**/*.{tsx,ts}", "./frontend/**/*.tsx"],
  darkMode: "class",
  theme: {
    extend: {
      colors: Object.fromEntries([
        "background", "foreground", "muted", "muted-foreground", "primary",
        "primary-foreground", "border", "input", "ring", "card", "popover",
        "popover-foreground", "accent", "accent-foreground", "secondary",
        "secondary-foreground", "destructive", "destructive-foreground", "control",
        "primary-hover", "secondary-hover", "placeholder-foreground",
        "accent-emerald", "accent-emerald-foreground", "error-background", "error-foreground",
      ].map(name => [name, `hsl(var(--${name}) / <alpha-value>)`])),
      borderRadius: { sm: "calc(var(--radius) - 4px)", md: "calc(var(--radius) - 2px)", lg: "var(--radius)" },
      fontFamily: { sans: ["Inter Variable", ...fontFamily.sans], mono: ["JetBrains Mono Variable", ...fontFamily.mono] },
      fontSize: { xxs: "11px", mmd: "13px" },
      screens: { mdd: "45rem", xl: "1200px", "2xl": "1400px" },
    },
  },
  plugins: [require("tailwindcss-animate")],
};

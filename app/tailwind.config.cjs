module.exports = {
  content: ["./index.html", "./shell/**/*.{tsx,ts}", "./frontend/**/*.tsx"],
  darkMode: "class",
  theme: {
    extend: {
      colors: Object.fromEntries([
        "background", "foreground", "muted", "muted-foreground", "primary",
        "primary-foreground", "border", "input", "ring", "card", "popover",
        "popover-foreground", "accent", "accent-foreground", "secondary",
        "secondary-foreground", "destructive", "destructive-foreground",
      ].map(name => [name, `hsl(var(--${name}) / <alpha-value>)`])),
    },
  },
};

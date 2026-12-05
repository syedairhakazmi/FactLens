import { Sun, Moon } from "lucide-react";
import { useTheme, setTheme } from "./theme.js";

export default function ThemeToggle() {
  const theme = useTheme();
  const next = theme === "dark" ? "light" : "dark";
  return (
    <button
      type="button"
      onClick={() => setTheme(next)}
      className="fl-theme-toggle"
      aria-label={`Switch to ${next} theme`}
      title={`Switch to ${next} theme`}
    >
      <Sun className="fl-sun" aria-hidden="true" />
      <Moon className="fl-moon" aria-hidden="true" />
    </button>
  );
}

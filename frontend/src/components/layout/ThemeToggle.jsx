import { Moon, Sun } from "lucide-react";
import { useTheme } from "../../context/ThemeContext";

export default function ThemeToggle() {
  const { isDark, toggleTheme } = useTheme();

  return (
    <button
      type="button"
      onClick={toggleTheme}
      title={isDark ? "Switch to warm light theme" : "Switch to dark theme"}
      aria-label={isDark ? "Switch to light mode" : "Switch to dark mode"}
      className="floating-pill group inline-flex h-10 w-10 items-center justify-center text-zinc-600 hover:border-zinc-300 hover:bg-surface-raised hover:text-navy-900 focus:outline-none focus:ring-2 focus:ring-brand-400/30"
    >
      {isDark ? (
        <Sun className="h-[18px] w-[18px] text-amber-300 transition-transform duration-300 group-hover:rotate-45" />
      ) : (
        <Moon className="h-[17px] w-[17px] text-zinc-700 transition-transform duration-300 group-hover:-rotate-12" />
      )}
    </button>
  );
}

import { useCallback, useEffect, useState } from "react";

export function useLoop(delay = 2600, paused = false) {
  const [key, setKey] = useState(0);

  const incrementKey = useCallback(() => {
    setKey((prev) => prev + 1);
  }, []);

  useEffect(() => {
    if (paused) return undefined;

    const prefersReducedMotion =
      typeof window !== "undefined" &&
      window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    if (prefersReducedMotion) return undefined;

    const interval = window.setInterval(() => {
      if (typeof document === "undefined" || !document.hidden) {
        incrementKey();
      }
    }, delay);

    return () => window.clearInterval(interval);
  }, [delay, incrementKey, paused]);

  return { key };
}

export default function AnimatedPlaceholder({
  items,
  visible = true,
  delay = 2600,
  className = "",
}) {
  const { key } = useLoop(delay, !visible);
  const currentIndex = items.length > 0 ? key % items.length : 0;
  const prevIndex =
    key > 0 && items.length > 0 ? (key - 1) % items.length : null;

  if (!visible || items.length === 0) return null;

  return (
    <div
      aria-hidden="true"
      className={`pointer-events-none select-none overflow-hidden ${className}`}
    >
      <div className="relative h-[1.5em] w-full overflow-hidden">
        {prevIndex !== null && (
          <span
            key={`out-${key}`}
            className="animate-placeholder-out absolute inset-x-0 top-0 block truncate text-zinc-400"
          >
            {items[prevIndex]}
          </span>
        )}
        <span
          key={`in-${key}`}
          className={`${
            key > 0 ? "animate-placeholder-in" : ""
          } absolute inset-x-0 top-0 block truncate text-zinc-400`}
        >
          {items[currentIndex]}
        </span>
      </div>
    </div>
  );
}

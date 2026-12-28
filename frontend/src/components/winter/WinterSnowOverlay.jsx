import { useEffect, useRef } from "react";
import { useTheme } from "../../context/ThemeContext";

function createFlake(width, height, initial = false) {
  return {
    x: Math.random() * width,
    y: initial ? Math.random() * height : -12 - Math.random() * 40,
    radius: 1.2 + Math.random() * 2.5,
    speedY: 0.28 + Math.random() * 0.58,
    driftAmp: 0.16 + Math.random() * 0.28,
    driftFreq: 0.008 + Math.random() * 0.012,
    phase: Math.random() * Math.PI * 2,
    opacity: 0.35 + Math.random() * 0.5,
    windVx: 0,
    isCrystal: Math.random() > 0.72,
    angle: Math.random() * Math.PI,
    spin: (Math.random() - 0.5) * 0.012,
  };
}

export default function WinterSnowOverlay({ active }) {
  const canvasRef = useRef(null);
  const { isDark } = useTheme();
  const themeRef = useRef(isDark);

  useEffect(() => {
    themeRef.current = isDark;
  }, [isDark]);

  useEffect(() => {
    if (!active) return;
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const prefersReducedMotion =
      typeof window !== "undefined" &&
      window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    const isFinePointer =
      typeof window !== "undefined" &&
      window.matchMedia?.("(hover: hover) and (pointer: fine)").matches;

    let width = window.innerWidth;
    let height = window.innerHeight;
    let dpr = Math.min(window.devicePixelRatio || 1, 2);

    const resize = () => {
      width = window.innerWidth;
      height = window.innerHeight;
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    resize();

    const targetCount = width < 768 ? 20 : 45;
    const flakes = Array.from({ length: targetCount }, () =>
      createFlake(width, height, true)
    );

    // Lightweight pointer tracking — zero React re-renders
    const pointer = { x: -9999, y: -9999, vx: 0, lastX: null, lastTime: 0 };

    const handleMouseMove = (e) => {
      const now = performance.now();
      if (pointer.lastX !== null) {
        const dt = Math.max(now - pointer.lastTime, 16);
        const instantVx = ((e.clientX - pointer.lastX) / dt) * 16;
        // Clamp gentle wind impulse
        pointer.vx = Math.max(-2.6, Math.min(2.6, instantVx * 0.25));
      }
      pointer.x = e.clientX;
      pointer.y = e.clientY;
      pointer.lastX = e.clientX;
      pointer.lastTime = now;
    };

    const handleMouseLeave = () => {
      pointer.lastX = null;
      pointer.vx = 0;
    };

    const drawCrystal = (x, y, r, angle, fill) => {
      ctx.save();
      ctx.translate(x, y);
      ctx.rotate(angle);
      ctx.strokeStyle = fill;
      ctx.lineWidth = Math.max(0.7, r * 0.26);
      ctx.lineCap = "round";
      for (let i = 0; i < 3; i++) {
        ctx.beginPath();
        ctx.moveTo(-r * 1.15, 0);
        ctx.lineTo(r * 1.15, 0);
        ctx.stroke();
        ctx.rotate(Math.PI / 3);
      }
      ctx.restore();
    };

    const drawFrame = () => {
      ctx.clearRect(0, 0, width, height);
      const dark = themeRef.current;

      for (let i = 0; i < flakes.length; i++) {
        const f = flakes[i];

        if (dark) {
          ctx.shadowColor = "transparent";
          ctx.shadowBlur = 0;
          ctx.shadowOffsetY = 0;
          const fill = `rgba(244, 240, 232, ${(f.opacity * 0.85).toFixed(3)})`;
          if (f.isCrystal) {
            drawCrystal(f.x, f.y, f.radius, f.angle, fill);
          } else {
            ctx.beginPath();
            ctx.arc(f.x, f.y, f.radius, 0, Math.PI * 2);
            ctx.fillStyle = fill;
            ctx.fill();
          }
        } else {
          // Light mode ONLY: soft warm-taupe shadow under each snowflake so it stays clearly visible on beige
          ctx.save();
          ctx.shadowColor = "rgba(92, 76, 56, 0.52)";
          ctx.shadowBlur = 4.5;
          ctx.shadowOffsetX = 0;
          ctx.shadowOffsetY = 1.6;
          const fill = `rgba(255, 253, 248, ${Math.min(1, f.opacity * 1.15).toFixed(3)})`;
          if (f.isCrystal) {
            drawCrystal(f.x, f.y, f.radius * 1.05, f.angle, fill);
          } else {
            ctx.beginPath();
            ctx.arc(f.x, f.y, f.radius + 0.35, 0, Math.PI * 2);
            ctx.fillStyle = fill;
            ctx.fill();
          }
          ctx.restore();
        }
      }
    };

    if (prefersReducedMotion) {
      const handleStaticResize = () => {
        resize();
        drawFrame();
      };
      drawFrame();
      window.addEventListener("resize", handleStaticResize);
      return () => {
        window.removeEventListener("resize", handleStaticResize);
        ctx.clearRect(0, 0, width, height);
      };
    }

    let rafId = null;
    let tick = 0;

    const animate = () => {
      tick += 1;

      // Decay cursor velocity gently
      pointer.vx *= 0.92;
      if (Math.abs(pointer.vx) < 0.01) pointer.vx = 0;

      for (let i = 0; i < flakes.length; i++) {
        const f = flakes[i];

        // Subtle localised wind influence near cursor
        if (isFinePointer && Math.abs(pointer.vx) > 0.02) {
          const dx = f.x - pointer.x;
          const dy = f.y - pointer.y;
          const distSq = dx * dx + dy * dy;
          const radius = 170;
          if (distSq < radius * radius) {
            const influence = 1 - Math.sqrt(distSq) / radius;
            f.windVx += pointer.vx * influence * 0.14;
          }
        }

        // Smooth return to normal trajectory
        f.windVx *= 0.955;

        const naturalDrift = Math.sin(tick * f.driftFreq + f.phase) * f.driftAmp;
        f.x += naturalDrift + f.windVx;
        f.y += f.speedY;
        f.angle += f.spin;

        if (f.y > height + 14) {
          Object.assign(f, createFlake(width, height, false));
        } else if (f.x < -16) {
          f.x = width + 12;
        } else if (f.x > width + 16) {
          f.x = -12;
        }
      }

      drawFrame();
      rafId = window.requestAnimationFrame(animate);
    };

    const handleResize = () => {
      resize();
    };

    window.addEventListener("resize", handleResize);
    if (isFinePointer) {
      window.addEventListener("mousemove", handleMouseMove, { passive: true });
      window.addEventListener("mouseleave", handleMouseLeave);
    }

    rafId = window.requestAnimationFrame(animate);

    return () => {
      if (rafId !== null) window.cancelAnimationFrame(rafId);
      window.removeEventListener("resize", handleResize);
      if (isFinePointer) {
        window.removeEventListener("mousemove", handleMouseMove);
        window.removeEventListener("mouseleave", handleMouseLeave);
      }
      ctx.clearRect(0, 0, width, height);
    };
  }, [active]);

  if (!active) return null;

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-[15]"
    />
  );
}

import { useEffect, useRef } from "react";
import { useTheme } from "../../context/ThemeContext";

const BINS = 96;
const BASE_MIN_HEIGHT = 2.5;
const BASE_MAX_HEIGHT = 7.5;
const PILE_CAP_HEIGHT = 15.5; // Hard visual ceiling — subtle & tasteful
const BRUSH_RADIUS_PX = 42;

function createBaseProfile(count) {
  const arr = new Float32Array(count);
  for (let i = 0; i < count; i++) {
    const t = i / (count - 1);
    // Smooth organic taper at left/right rounded corners
    const edgeFade = Math.sin(Math.PI * Math.pow(t, 0.92));
    const wave =
      0.52 +
      0.24 * Math.sin(t * Math.PI * 3.8 + 0.4) +
      0.16 * Math.sin(t * Math.PI * 8.2 + 1.3) +
      0.08 * Math.sin(t * Math.PI * 14.5 + 0.7);
    const h = BASE_MIN_HEIGHT + (BASE_MAX_HEIGHT - BASE_MIN_HEIGHT) * wave;
    arr[i] = Math.max(0.8, h * (0.28 + 0.72 * edgeFade));
  }
  return arr;
}

function createPileTargets(count) {
  const arr = new Float32Array(count);
  // Subtle organic mounds that slowly form in a few spots up to PILE_CAP_HEIGHT
  const moundA = 0.22 + Math.random() * 0.14;
  const moundB = 0.52 + Math.random() * 0.16;
  const moundC = 0.78 + Math.random() * 0.08;
  for (let i = 0; i < count; i++) {
    const t = i / (count - 1);
    const edgeFade = Math.sin(Math.PI * t);
    const g1 = Math.exp(-Math.pow((t - moundA) / 0.12, 2)) * 6.8;
    const g2 = Math.exp(-Math.pow((t - moundB) / 0.15, 2)) * 5.6;
    const g3 = Math.exp(-Math.pow((t - moundC) / 0.11, 2)) * 6.2;
    const val = (BASE_MAX_HEIGHT * 0.7 + g1 + g2 + g3) * (0.25 + 0.75 * edgeFade);
    arr[i] = Math.min(PILE_CAP_HEIGHT, Math.max(1.2, val));
  }
  return arr;
}

export default function SnowmanDecoration({ snowfallOn = false }) {
  const { isDark } = useTheme();
  const themeRef = useRef(isDark);
  const snowOnRef = useRef(snowfallOn);

  const driftCanvasRef = useRef(null);
  const snowmanRef = useRef(null);
  const headGroupRef = useRef(null);
  const eyesGroupRef = useRef(null);
  const noseGroupRef = useRef(null);
  const noseTipRef = useRef(null);

  useEffect(() => {
    themeRef.current = isDark;
  }, [isDark]);

  useEffect(() => {
    snowOnRef.current = snowfallOn;
  }, [snowfallOn]);

  // 1. Brushable snow drift on top of the central input container + gentle capped pile-up
  useEffect(() => {
    const canvas = driftCanvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const prefersReducedMotion =
      typeof window !== "undefined" &&
      window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    const isFinePointer =
      typeof window !== "undefined" &&
      window.matchMedia?.("(hover: hover) and (pointer: fine)").matches;

    const base = createBaseProfile(BINS);
    const pileTarget = createPileTargets(BINS);
    const heights = new Float32Array(base);
    // Tiny flying puffs kicked up when brushing snow away
    const puffs = [];

    let width = 672;
    const height = 46; // Extra height so snow drapes cleanly down over both rounded corners
    const cornerRadius = 22;
    const topEdgeY = 22; // Matches the outer top border edge precisely
    let dpr = Math.min(window.devicePixelRatio || 1, 2);

    const resize = () => {
      const parent = canvas.parentElement;
      if (!parent) return;
      // Use outer border-box width so the drift aligns flush with the left & right rounded borders
      const box = parent.parentElement || parent;
      width = Math.max(220, box.getBoundingClientRect().width);
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    resize();

    // Follows the exact outer arc of the rounded-[22px] border symmetrically on both sides
    const getContourY = (x) => {
      const r = cornerRadius;
      if (x < r) {
        const dx = r - x;
        return topEdgeY + r - Math.sqrt(Math.max(0, r * r - dx * dx));
      }
      if (x > width - r) {
        const dx = x - (width - r);
        return topEdgeY + r - Math.sqrt(Math.max(0, r * r - dx * dx));
      }
      return topEdgeY;
    };

    const drawDrift = () => {
      ctx.clearRect(0, 0, width, height);
      const dark = themeRef.current;

      // Soft horizontal fade into the extreme left and right edges of the rounded corners
      const fadeGrad = ctx.createLinearGradient(0, 0, width, 0);
      const rgb = dark ? "234, 229, 219" : "251, 249, 244";
      const alphaCore = dark ? 0.95 : 0.98;
      const edgeStop = Math.min(0.09, 28 / Math.max(width, 1));
      fadeGrad.addColorStop(0, `rgba(${rgb}, 0)`);
      fadeGrad.addColorStop(edgeStop * 0.4, `rgba(${rgb}, ${(alphaCore * 0.45).toFixed(3)})`);
      fadeGrad.addColorStop(edgeStop, `rgba(${rgb}, ${alphaCore})`);
      fadeGrad.addColorStop(1 - edgeStop, `rgba(${rgb}, ${alphaCore})`);
      fadeGrad.addColorStop(1 - edgeStop * 0.4, `rgba(${rgb}, ${(alphaCore * 0.45).toFixed(3)})`);
      fadeGrad.addColorStop(1, `rgba(${rgb}, 0)`);

      const strokeGrad = ctx.createLinearGradient(0, 0, width, 0);
      const sRgb = dark ? "255, 250, 240" : "155, 140, 118";
      const sAlpha = dark ? 0.2 : 0.34;
      strokeGrad.addColorStop(0, `rgba(${sRgb}, 0)`);
      strokeGrad.addColorStop(edgeStop, `rgba(${sRgb}, ${sAlpha})`);
      strokeGrad.addColorStop(1 - edgeStop, `rgba(${sRgb}, ${sAlpha})`);
      strokeGrad.addColorStop(1, `rgba(${sRgb}, 0)`);

      const stepX = width / (BINS - 1);

      ctx.beginPath();
      // Start exactly on left corner edge
      ctx.moveTo(0, getContourY(0) + 0.5);

      // Upper organic snow surface tapering smoothly to 0 right at both rounded corners
      for (let i = 0; i < BINS; i++) {
        const x = i * stepX;
        const baseY = getContourY(x);
        const t = i / (BINS - 1);
        const distFromEdge = Math.min(t, 1 - t);
        const cornerTaper = Math.sin((Math.PI * Math.min(distFromEdge / 0.1, 1)) / 2);
        const thickness = heights[i] * cornerTaper;
        const y = baseY - thickness;

        if (i === 0) {
          ctx.lineTo(x, y);
        } else {
          const prevX = (i - 1) * stepX;
          const prevBaseY = getContourY(prevX);
          const pt = (i - 1) / (BINS - 1);
          const prevDist = Math.min(pt, 1 - pt);
          const prevTaper = Math.sin((Math.PI * Math.min(prevDist / 0.1, 1)) / 2);
          const prevY = prevBaseY - heights[i - 1] * prevTaper;
          const midX = (prevX + x) * 0.5;
          const midY = (prevY + y) * 0.5;
          ctx.quadraticCurveTo(prevX, prevY, midX, midY);
        }
      }

      ctx.lineTo(width, getContourY(width));

      // Trace back along the EXACT outer border contour so zero gap or overhang appears
      for (let i = BINS - 1; i >= 0; i--) {
        const x = i * stepX;
        ctx.lineTo(x, getContourY(x) + 0.6);
      }
      ctx.closePath();

      ctx.fillStyle = fadeGrad;
      ctx.fill();
      ctx.lineWidth = 0.75;
      ctx.strokeStyle = strokeGrad;
      ctx.stroke();

      // Tiny brushed snow puffs
      for (let i = 0; i < puffs.length; i++) {
        const p = puffs[i];
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
        ctx.fillStyle = dark
          ? `rgba(240, 235, 226, ${p.a.toFixed(3)})`
          : `rgba(255, 253, 248, ${p.a.toFixed(3)})`;
        ctx.fill();
      }
    };

    if (prefersReducedMotion) {
      drawDrift();
      const onStaticResize = () => {
        resize();
        drawDrift();
      };
      window.addEventListener("resize", onStaticResize);
      return () => {
        window.removeEventListener("resize", onStaticResize);
        ctx.clearRect(0, 0, width, height);
      };
    }

    let pointerLastX = null;

    const handleMove = (e) => {
      const rect = canvas.getBoundingClientRect();
      const lx = e.clientX - rect.left;
      const ly = e.clientY - rect.top;

      // Active brush zone slightly above & below the top edge of the input box
      if (lx >= -BRUSH_RADIUS_PX && lx <= width + BRUSH_RADIUS_PX && ly >= -22 && ly <= height + 18) {
        const vx = pointerLastX !== null ? lx - pointerLastX : 0;
        const speedBoost = Math.min(1.6, 0.55 + Math.abs(vx) * 0.08);
        const stepX = width / (BINS - 1);

        for (let i = 0; i < BINS; i++) {
          const bx = i * stepX;
          const dist = Math.abs(bx - lx);
          if (dist < BRUSH_RADIUS_PX) {
            const influence = Math.pow(1 - dist / BRUSH_RADIUS_PX, 1.45);
            const removed = Math.min(heights[i], influence * 2.1 * speedBoost);
            if (removed > 0.08) {
              heights[i] = Math.max(0.25, heights[i] - removed);
              // Push a tiny fraction softly outward to form a realistic brushed rim
              const dir = bx >= lx ? 1 : -1;
              const sideIdx = i + dir * 2;
              if (sideIdx >= 1 && sideIdx < BINS - 1) {
                heights[sideIdx] = Math.min(
                  PILE_CAP_HEIGHT,
                  heights[sideIdx] + removed * 0.14
                );
              }
            }
          }
        }

        // Spawn a couple tiny puffs on brisk brushing
        if (Math.abs(vx) > 2.2 && puffs.length < 28 && lx > 4 && lx < width - 4) {
          puffs.push({
            x: lx + (Math.random() - 0.5) * 12,
            y: topEdgeY - 4 - Math.random() * 4,
            vx: vx * 0.12 + (Math.random() - 0.5) * 1.1,
            vy: -0.7 - Math.random() * 0.9,
            r: 0.9 + Math.random() * 1.2,
            a: 0.85,
          });
        }
      }
      pointerLastX = lx;
    };

    const handleLeave = () => {
      pointerLastX = null;
    };

    let rafId = null;
    let frame = 0;
    let lastTime = performance.now();

    const animate = (now) => {
      const dtSec = Math.min(0.08, (now - lastTime) / 1000);
      lastTime = now;
      frame += 1;

      const isSnowing = snowOnRef.current;

      // Very gentle relaxation between neighboring bins for silky organic curves
      for (let i = 1; i < BINS - 1; i++) {
        const avg = (heights[i - 1] + heights[i + 1]) * 0.5;
        heights[i] += (avg - heights[i]) * 0.035;
      }

      // Within seconds, snow gently piles back up — capped at PILE_CAP_HEIGHT!
      // Faster & slightly higher organic mounds when snowfall is ON;
      // gentle subtle recovery back toward base profile when snowfall is OFF.
      for (let i = 0; i < BINS; i++) {
        const goal = isSnowing ? pileTarget[i] : base[i];
        const diff = goal - heights[i];
        if (diff > 0) {
          const rate = isSnowing ? 0.34 : 0.22; // gentle visible refill within ~4-8s
          heights[i] = Math.min(
            PILE_CAP_HEIGHT,
            heights[i] + diff * rate * dtSec + (isSnowing ? 0.25 * dtSec : 0.12 * dtSec)
          );
          if (heights[i] > goal) heights[i] = goal;
        } else if (diff < 0 && !isSnowing) {
          // Very softly settle extra mound height only if snowfall stopped? Keep subtle so snow feels cozy!
          heights[i] = Math.max(goal, heights[i] + diff * 0.02 * dtSec);
        }
      }

      // Occasional tiny random landing bump when snowfall is ON (strictly capped!)
      if (isSnowing && frame % 10 === 0) {
        const idx = 2 + Math.floor(Math.random() * (BINS - 4));
        const edgeFade = Math.sin((Math.PI * idx) / (BINS - 1));
        const maxAtIdx = Math.min(PILE_CAP_HEIGHT, pileTarget[idx] + 1.2 * edgeFade);
        if (heights[idx] < maxAtIdx) {
          heights[idx] = Math.min(maxAtIdx, heights[idx] + 0.55);
        }
      }

      // Update tiny brush puffs
      for (let i = puffs.length - 1; i >= 0; i--) {
        const p = puffs[i];
        p.x += p.vx;
        p.y += p.vy;
        p.vy += 0.055;
        p.a -= 0.028;
        if (p.a <= 0.02 || p.y > height + 4) {
          puffs.splice(i, 1);
        }
      }

      drawDrift();
      rafId = window.requestAnimationFrame(animate);
    };

    const onResize = () => resize();
    window.addEventListener("resize", onResize);
    if (isFinePointer) {
      window.addEventListener("mousemove", handleMove, { passive: true });
      window.addEventListener("mouseleave", handleLeave);
    }

    rafId = window.requestAnimationFrame(animate);

    return () => {
      if (rafId !== null) window.cancelAnimationFrame(rafId);
      window.removeEventListener("resize", onResize);
      if (isFinePointer) {
        window.removeEventListener("mousemove", handleMove);
        window.removeEventListener("mouseleave", handleLeave);
      }
      ctx.clearRect(0, 0, width, height);
    };
  }, []);

  // 2. Full snowman FACE cursor tracking (head slight turn + both black dot eyes + carrot nose!)
  useEffect(() => {
    const snowmanEl = snowmanRef.current;
    const headEl = headGroupRef.current;
    const eyesEl = eyesGroupRef.current;
    const noseGroup = noseGroupRef.current;
    const noseTip = noseTipRef.current;
    if (!snowmanEl || !headEl || !eyesEl || !noseGroup || !noseTip) return;

    const isFinePointer =
      typeof window !== "undefined" &&
      window.matchMedia?.("(hover: hover) and (pointer: fine)").matches;
    const prefersReducedMotion =
      typeof window !== "undefined" &&
      window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

    if (!isFinePointer || prefersReducedMotion) {
      headEl.setAttribute("transform", "translate(0, 0)");
      eyesEl.setAttribute("transform", "translate(0, 0)");
      noseGroup.setAttribute("transform", "translate(0, 0)");
      noseTip.setAttribute("d", "M28 21.8 L34.4 23.1 L28 24.4 Z");
      return;
    }

    let targetX = 0;
    let targetY = 0;
    let currentX = 0;
    let currentY = 0;
    let rafId = null;

    const applyFace = (nx, ny) => {
      // nx, ny are normalized in [-1, 1]
      // Whole head shifts gently like a tactile parallax turn
      const headTx = nx * 1.15;
      const headTy = ny * 0.85;
      headEl.setAttribute(
        "transform",
        `translate(${headTx.toFixed(2)}, ${headTy.toFixed(2)})`
      );

      // Both simple black dot eyes look smoothly toward the cursor (bounded inside face)
      const eyeTx = nx * 3.1;
      const eyeTy = ny * 2.2;
      eyesEl.setAttribute(
        "transform",
        `translate(${eyeTx.toFixed(2)}, ${eyeTy.toFixed(2)})`
      );

      // Carrot nose base shifts in 3D parallax AND tip points naturally toward the cursor
      const noseBaseX = 28 + nx * 3.4;
      const noseBaseY = 23.0 + ny * 2.1;
      const tipLengthX = nx * 6.8 + (Math.abs(nx) < 0.15 ? 1.2 * (nx >= 0 ? 1 : -1) : 0);
      const tipLengthY = ny * 3.8;
      const tipX = noseBaseX + tipLengthX;
      const tipY = noseBaseY + tipLengthY;

      // Perpendicular half-base so the carrot always tapers cleanly from every angle
      const dirLen = Math.hypot(tipX - noseBaseX, tipY - noseBaseY) || 1;
      const perpX = (-(tipY - noseBaseY) / dirLen) * 1.4;
      const perpY = ((tipX - noseBaseX) / dirLen) * 1.4;
      noseGroup.setAttribute("transform", "translate(0, 0)");
      noseTip.setAttribute(
        "d",
        `M${(noseBaseX + perpX).toFixed(2)} ${(noseBaseY + perpY).toFixed(2)} L${tipX.toFixed(2)} ${tipY.toFixed(2)} L${(noseBaseX - perpX).toFixed(2)} ${(noseBaseY - perpY).toFixed(2)} Z`
      );
    };

    const step = () => {
      currentX += (targetX - currentX) * 0.16;
      currentY += (targetY - currentY) * 0.16;
      applyFace(currentX, currentY);

      if (Math.abs(targetX - currentX) > 0.005 || Math.abs(targetY - currentY) > 0.005) {
        rafId = window.requestAnimationFrame(step);
      } else {
        rafId = null;
      }
    };

    const handleMove = (e) => {
      const rect = snowmanEl.getBoundingClientRect();
      const headX = rect.left + rect.width * 0.5;
      const headY = rect.top + rect.height * 0.34;
      const dx = e.clientX - headX;
      const dy = e.clientY - headY;
      const dist = Math.hypot(dx, dy) || 1;
      const strength = Math.min(1, dist / 140);
      targetX = (dx / dist) * strength;
      targetY = (dy / dist) * strength;

      if (rafId === null) {
        rafId = window.requestAnimationFrame(step);
      }
    };

    window.addEventListener("mousemove", handleMove, { passive: true });
    return () => {
      window.removeEventListener("mousemove", handleMove);
      if (rafId !== null) window.cancelAnimationFrame(rafId);
    };
  }, []);

  const snowFill = isDark ? "#eae5db" : "#fbf9f4";
  const snowShade = isDark ? "#cbc4b6" : "#dfd7c9";
  const snowStroke = isDark ? "rgba(255,250,240,0.22)" : "rgba(155,140,118,0.38)";
  const eyeColor = "#1a1816";
  const noseColor = isDark ? "#d9894a" : "#c97434";

  return (
    <div aria-hidden="true" className="pointer-events-none select-none">
      {/* Interactive brushable snow drift canvas aligned flush with the outer border box */}
      <canvas
        ref={driftCanvasRef}
        className="pointer-events-none absolute -left-[1px] -right-[1px] -top-[23px] h-[46px] w-[calc(100%+2px)]"
      />

      {/* Cute minimal two-snowball snowman sitting squarely ON the top edge, clear of the input interior */}
      <div
        ref={snowmanRef}
        className="absolute -top-[44px] right-7 h-[48px] w-[42px] sm:-top-[55px] sm:right-10 sm:h-[60px] sm:w-[52px]"
      >
        <svg
          viewBox="0 0 56 64"
          className="h-full w-full overflow-visible drop-shadow-[0_2px_4px_rgba(0,0,0,0.16)]"
        >
          {/* Soft base contact shadow flush on the top edge (not bleeding into textarea) */}
          <ellipse
            cx="28"
            cy="58"
            rx="13.5"
            ry="2.2"
            fill={isDark ? "rgba(0,0,0,0.38)" : "rgba(110,94,72,0.2)"}
          />

          {/* Lower body snowball */}
          <circle
            cx="28"
            cy="43"
            r="15.5"
            fill={snowFill}
            stroke={snowStroke}
            strokeWidth="0.9"
          />
          <path
            d="M40 34 A15.5 15.5 0 0 1 17 54 A15 15 0 0 0 40 34 Z"
            fill={snowShade}
            opacity="0.45"
          />

          {/* Full head group shifts slightly with cursor for a cohesive 3D face turn */}
          <g ref={headGroupRef} transform="translate(0, 0)">
            {/* Head snowball */}
            <circle
              cx="28"
              cy="21"
              r="11.5"
              fill={snowFill}
              stroke={snowStroke}
              strokeWidth="0.9"
            />
            <path
              d="M36.5 14 A11.5 11.5 0 0 1 20 29 A11.2 11.2 0 0 0 36.5 14 Z"
              fill={snowShade}
              opacity="0.4"
            />

            {/* Two simple black dot eyes following the cursor */}
            <g ref={eyesGroupRef} transform="translate(0, 0)">
              <circle cx="24" cy="18.8" r="1.45" fill={eyeColor} />
              <circle cx="31.5" cy="18.8" r="1.45" fill={eyeColor} />
            </g>

            {/* Carrot nose — base parallax + tip dynamically points toward the cursor */}
            <g ref={noseGroupRef} transform="translate(0, 0)">
              <path
                ref={noseTipRef}
                d="M28 21.8 L34.4 23.1 L28 24.4 Z"
                fill={noseColor}
                stroke={isDark ? "rgba(0,0,0,0.18)" : "rgba(120,60,20,0.22)"}
                strokeWidth="0.4"
                strokeLinejoin="round"
              />
            </g>
          </g>
        </svg>
      </div>
    </div>
  );
}

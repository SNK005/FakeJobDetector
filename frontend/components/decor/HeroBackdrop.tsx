/** Landing-page atmosphere: flowing lime light waves on both sides, a luminous horizon arc, a fine grid
 *  and a few stars. Pure SVG/CSS, decorative only. The centre column is kept dark so the heading stays
 *  readable. */
export function HeroBackdrop() {
  const waves = Array.from({ length: 9 }, (_, i) => i);
  return (
    <div aria-hidden className="pointer-events-none absolute inset-0 overflow-hidden">
      <div className="bg-grid mask-radial absolute inset-0 opacity-50" />

      {/* soft top glow */}
      <div className="absolute -top-40 left-1/2 h-[460px] w-[820px] -translate-x-1/2 rounded-full bg-primary/[0.09] blur-[110px]" />

      {/* flowing waves, mirrored left and right */}
      <svg className="animate-drift absolute -left-40 top-24 h-[620px] w-[760px] opacity-70 sm:-left-24 lg:left-[-6%]" viewBox="0 0 760 620" fill="none">
        <defs>
          <linearGradient id="wave-l" x1="0" y1="0" x2="760" y2="0" gradientUnits="userSpaceOnUse">
            <stop offset="0" stopColor="#b9ff39" stopOpacity="0" />
            <stop offset="0.45" stopColor="#b9ff39" stopOpacity="0.55" />
            <stop offset="1" stopColor="#d5ff80" stopOpacity="0" />
          </linearGradient>
        </defs>
        {waves.map((i) => (
          <path key={i} d={`M-40 ${470 - i * 14} C 160 ${300 - i * 22}, 330 ${640 - i * 8}, 800 ${210 + i * 16}`}
            stroke="url(#wave-l)" strokeWidth={i === 4 ? 1.6 : 0.8} opacity={1 - Math.abs(i - 4) * 0.18} />
        ))}
      </svg>
      <svg className="animate-drift absolute -right-40 top-10 h-[620px] w-[760px] -scale-x-100 opacity-60 [animation-delay:-9s] sm:-right-24 lg:right-[-6%]" viewBox="0 0 760 620" fill="none">
        <defs>
          <linearGradient id="wave-r" x1="0" y1="0" x2="760" y2="0" gradientUnits="userSpaceOnUse">
            <stop offset="0" stopColor="#b8c2bb" stopOpacity="0" />
            <stop offset="0.5" stopColor="#b8c2bb" stopOpacity="0.35" />
            <stop offset="0.8" stopColor="#b9ff39" stopOpacity="0.45" />
            <stop offset="1" stopColor="#b9ff39" stopOpacity="0" />
          </linearGradient>
        </defs>
        {waves.map((i) => (
          <path key={i} d={`M-40 ${420 + i * 12} C 200 ${260 + i * 18}, 360 ${600 - i * 14}, 800 ${300 - i * 12}`}
            stroke="url(#wave-r)" strokeWidth={i === 3 ? 1.4 : 0.7} opacity={1 - Math.abs(i - 3) * 0.15} />
        ))}
      </svg>

      {/* keep the text column calm */}
      <div className="absolute left-1/2 top-0 h-full w-[min(780px,100%)] -translate-x-1/2 bg-[radial-gradient(ellipse_at_center,rgba(9,13,11,0.85)_0%,rgba(9,13,11,0.4)_45%,transparent_70%)]" />

      {/* luminous horizon arc at the bottom of the hero */}
      <div className="absolute -bottom-[1180px] left-1/2 size-[1500px] -translate-x-1/2 rounded-full border-t border-primary/40 bg-[radial-gradient(circle_at_50%_0%,#121a12_0%,#090d0b_45%)] shadow-[0_-30px_120px_-20px_rgba(185,255,57,0.35)] sm:-bottom-[1140px]" />

      {/* fade the arc into the next section instead of cutting it off */}
      <div className="absolute inset-x-0 bottom-0 h-40 bg-gradient-to-b from-transparent to-background" />

      {/* a few stars */}
      {[[12, 22], [86, 18], [72, 42], [20, 58], [92, 64], [6, 40], [56, 12]].map(([x, y]) => (
        <span key={`${x}-${y}`} className="absolute size-[3px] rounded-full bg-white/70 shadow-[0_0_8px_2px_rgba(255,255,255,0.35)]" style={{ left: `${x}%`, top: `${y}%` }} />
      ))}
    </div>
  );
}

/** A smaller horizon glow for closing call-to-action sections. */
export function HorizonGlow() {
  return (
    <div aria-hidden className="pointer-events-none absolute inset-0 overflow-hidden">
      <div className="absolute -top-[1340px] left-1/2 size-[1400px] -translate-x-1/2 rounded-full border-b border-primary/35 shadow-[0_40px_120px_-30px_rgba(185,255,57,0.3)]" />
      <div className="bg-grid mask-radial absolute inset-0 opacity-40" />
    </div>
  );
}

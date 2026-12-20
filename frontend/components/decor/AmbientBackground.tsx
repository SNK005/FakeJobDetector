/** Restrained site-wide atmosphere: a faint lime glow at the top and a technical grid that fades out.
 *  Fixed behind all content and ignored by assistive technology. Pages that need more drama
 *  (the landing page) add their own backdrop on top of this. */
export function AmbientBackground() {
  return (
    <div aria-hidden className="pointer-events-none fixed inset-0 -z-10 overflow-hidden">
      <div className="bg-grid mask-fade-b absolute inset-x-0 top-0 h-[520px] opacity-60" />
      <div className="absolute -top-64 left-1/2 h-[520px] w-[900px] -translate-x-1/2 rounded-full bg-primary/[0.07] blur-[120px]" />
      <div className="absolute -right-40 top-1/3 h-[420px] w-[420px] rounded-full bg-[#2a3d30]/40 blur-[120px]" />
      <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_bottom,rgba(16,23,19,0.0)_0%,rgba(9,13,11,0.6)_70%)]" />
    </div>
  );
}

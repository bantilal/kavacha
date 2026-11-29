export default function PlaceholderPage({ title, phase }: { title: string; phase: string }) {
  return <div className="page"><h1 className="page-title">{title}</h1><p className="page-sub">Coming in {phase}.</p><div className="card" style={{padding:24}}><p className="muted" style={{margin:0}}>This section is visible in navigation per the UI design, but not implemented in Phase 1.</p></div></div>;
}

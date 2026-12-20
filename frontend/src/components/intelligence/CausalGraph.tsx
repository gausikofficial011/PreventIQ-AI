import React from 'react';

interface CausalNode {
  id: string;
  label: string;
  type: 'hypothesis' | 'symptom';
  score?: number;
  strength?: string;
  observed?: boolean;
}

interface CausalEdge {
  source: string;
  target: string;
  label: string;
  weight: number;
}

export function CausalGraph({ nodes, edges }: { nodes: CausalNode[]; edges: CausalEdge[] }) {
  const hyps = nodes.filter((n) => n.type === 'hypothesis');
  const syms = nodes.filter((n) => n.type === 'symptom');

  if (hyps.length === 0) {
    return <div className="py-8 text-center text-sm text-[#9AAAC0]">No causal graph generated for this run.</div>;
  }

  const width = 760;
  const maxRows = Math.max(hyps.length, syms.length, 3);
  const height = Math.max(280, maxRows * 76 + 50);

  const posMap: Record<string, { x: number; y: number }> = {};
  hyps.forEach((h, i) => {
    const gap = (height - 60) / Math.max(hyps.length, 1);
    posMap[h.id] = { x: 170, y: 40 + gap * i + gap / 2 };
  });
  syms.forEach((s, i) => {
    const gap = (height - 60) / Math.max(syms.length, 1);
    posMap[s.id] = { x: 590, y: 40 + gap * i + gap / 2 };
  });

  return (
    <div className="w-full overflow-x-auto">
      <svg viewBox={`0 0 ${width} ${height}`} className="w-full min-w-[600px]">
        <defs>
          <marker id="arrow-cyan" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="#00D5FF" />
          </marker>
        </defs>

        <text x="170" y="22" textAnchor="middle" fill="#9AAAC0" fontSize="11" fontWeight="600">
          COMPETING HYPOTHESES (CAUSAL CANDIDATES)
        </text>
        <text x="590" y="22" textAnchor="middle" fill="#9AAAC0" fontSize="11" fontWeight="600">
          OBSERVED SYMPTOMS
        </text>

        {edges.map((e, i) => {
          const p1 = posMap[e.source];
          const p2 = posMap[e.target];
          if (!p1 || !p2) return null;
          const midX = (p1.x + p2.x) / 2;
          const midY = (p1.y + p2.y) / 2 - 6;
          return (
            <g key={i}>
              <path
                d={`M ${p1.x + 125} ${p1.y} C ${midX} ${p1.y}, ${midX} ${p2.y}, ${p2.x - 115} ${p2.y}`}
                fill="none"
                stroke="#00D5FF"
                strokeOpacity={0.25 + e.weight * 0.65}
                strokeWidth={1.2 + e.weight * 2.2}
                markerEnd="url(#arrow-cyan)"
              />
              <rect x={midX - 24} y={midY - 8} width="48" height="15" rx="4" fill="#0C1524" stroke="#27354A" />
              <text x={midX} y={midY + 3} textAnchor="middle" fill="#7CE8FF" fontSize="9.5" fontFamily="monospace">
                {e.label}
              </text>
            </g>
          );
        })}

        {hyps.map((h) => {
          const p = posMap[h.id];
          const pct = Math.round((h.score || 0) * 100);
          const stroke = h.strength === 'strong' ? '#FF5268' : h.strength === 'moderate' ? '#FFB547' : '#3578FF';
          return (
            <g key={h.id}>
              <rect x={p.x - 125} y={p.y - 24} width="250" height="48" rx="10" fill="#151F31" stroke={stroke} strokeWidth="1.5" />
              <text x={p.x - 112} y={p.y - 3} fill="#F4F7FC" fontSize="11.5" fontWeight="600">
                {h.label.slice(0, 28)}
              </text>
              <text x={p.x - 112} y={p.y + 14} fill="#9AAAC0" fontSize="10" fontFamily="monospace">
                Posterior {pct}% • {h.strength || 'weak'}
              </text>
              <rect x={p.x + 70} y={p.y - 10} width="44" height="20" rx="6" fill={stroke} fillOpacity="0.18" />
              <text x={p.x + 92} y={p.y + 4} textAnchor="middle" fill={stroke} fontSize="10.5" fontWeight="700" fontFamily="monospace">
                {pct}%
              </text>
            </g>
          );
        })}

        {syms.map((s) => {
          const p = posMap[s.id];
          return (
            <g key={s.id}>
              <rect x={p.x - 115} y={p.y - 20} width="230" height="40" rx="10" fill="#0F1C2E" stroke={s.observed ? '#00E0B8' : '#27354A'} strokeWidth="1.4" />
              <circle cx={p.x - 98} cy={p.y} r="4" fill={s.observed ? '#00E0B8' : '#64748B'} />
              <text x={p.x - 86} y={p.y + 4} fill="#F4F7FC" fontSize="11" fontWeight="500">
                {s.label}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

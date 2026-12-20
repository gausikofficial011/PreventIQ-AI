import React from 'react';

interface PropNode {
  id: string;
  label: string;
  node_type: string;
  tier: number;
  is_origin?: boolean;
  is_downstream_risk?: boolean;
  betweenness_centrality?: number;
}

interface PropEdge {
  source: string;
  target: string;
  relationship: string;
  is_propagation_path?: boolean;
}

export function PropagationGraph({ nodes, edges }: { nodes: PropNode[]; edges: PropEdge[] }) {
  if (!nodes || nodes.length === 0) {
    return <div className="py-8 text-center text-sm text-[#9AAAC0]">No dependency graph available.</div>;
  }
  const tiers = new Map<number, PropNode[]>();
  nodes.forEach((n) => {
    const arr = tiers.get(n.tier) || [];
    arr.push(n);
    tiers.set(n.tier, arr);
  });
  const sortedTiers = Array.from(tiers.keys()).sort((a, b) => a - b);
  const width = 940;
  const height = 390;
  const pos: Record<string, { x: number; y: number }> = {};

  sortedTiers.forEach((t, ti) => {
    const col = tiers.get(t) || [];
    const x = 82 + (ti / Math.max(sortedTiers.length - 1, 1)) * (width - 164);
    col.forEach((n, ni) => {
      const y = ((ni + 1) / (col.length + 1)) * (height - 40) + 20;
      pos[n.id] = { x, y };
    });
  });

  return (
    <div className="w-full overflow-x-auto">
      <svg viewBox={`0 0 ${width} ${height}`} className="w-full min-w-[760px]">
        <defs>
          <marker id="arr-risk" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="#FF5268" />
          </marker>
          <marker id="arr-dim" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="#47607E" />
          </marker>
        </defs>

        {edges.map((e, i) => {
          const a = pos[e.source];
          const b = pos[e.target];
          if (!a || !b) return null;
          const active = !!e.is_propagation_path;
          return (
            <line
              key={i}
              x1={a.x}
              y1={a.y}
              x2={b.x}
              y2={b.y}
              stroke={active ? '#FF5268' : '#355070'}
              strokeWidth={active ? 2.4 : 1.2}
              strokeDasharray={active ? '6 3' : undefined}
              strokeOpacity={active ? 0.95 : 0.55}
              markerEnd={active ? 'url(#arr-risk)' : 'url(#arr-dim)'}
            />
          );
        })}

        {nodes.map((n) => {
          const p = pos[n.id];
          const stroke = n.is_origin
            ? '#FF5268'
            : n.is_downstream_risk
            ? '#FFB547'
            : n.node_type === 'sensor'
            ? '#00D5FF'
            : '#27354A';
          const fill = n.is_origin ? '#33121A' : n.is_downstream_risk ? '#291E0B' : '#151F31';
          return (
            <g key={n.id}>
              <rect x={p.x - 62} y={p.y - 21} width="124" height="42" rx="9" fill={fill} stroke={stroke} strokeWidth={n.is_origin ? 2.2 : 1.4} />
              <text x={p.x} y={p.y - 2} textAnchor="middle" fill="#F4F7FC" fontSize="10" fontWeight="600">
                {n.label.length > 18 ? n.label.slice(0, 17) + '…' : n.label}
              </text>
              <text x={p.x} y={p.y + 12} textAnchor="middle" fill="#9AAAC0" fontSize="8.8" fontFamily="monospace">
                {n.is_origin ? 'ORIGIN' : n.node_type.toUpperCase()}
              </text>
            </g>
          );
        })}
      </svg>
      <div className="mt-2 flex flex-wrap gap-4 text-[11px] text-[#9AAAC0]">
        <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm bg-[#FF5268]" /> Suspected Origin</span>
        <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm bg-[#FFB547]" /> Potential Downstream Impact</span>
        <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm bg-[#00D5FF]" /> Sensor Channel</span>
      </div>
    </div>
  );
}

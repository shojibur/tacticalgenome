import type { GraphEdge, GraphNode } from '../api/genome';

interface Genome2DProps {
  nodes: GraphNode[];
  edges: GraphEdge[];
  selectedId: string;
  onSelect: (id: string) => void;
}

export function Genome2D({ nodes, edges, selectedId, onSelect }: Genome2DProps) {
  const patterns = nodes.filter((node) => node.type === 'pattern');
  const abilities = nodes.filter((node) => node.type === 'ability');
  const positions = new Map<string, { x: number; y: number }>();
  patterns.forEach((node, index) => {
    const angle = (index / Math.max(patterns.length, 1)) * Math.PI * 2 - Math.PI / 2;
    positions.set(node.id, { x: 250 + Math.cos(angle) * 145, y: 145 + Math.sin(angle) * 100 });
  });
  abilities.forEach((node, index) => {
    const angle = (index / Math.max(abilities.length, 1)) * Math.PI * 2;
    positions.set(node.id, { x: 250 + Math.cos(angle) * 65, y: 145 + Math.sin(angle) * 45 });
  });
  const relatedToSelected = new Set([selectedId]);
  for (const edge of edges) {
    if (edge.source === selectedId) relatedToSelected.add(edge.target);
    if (edge.target === selectedId) relatedToSelected.add(edge.source);
  }

  return (
    <div className="fallback-workspace" aria-label="Two-dimensional tactical genome graph">
      <svg className="fallback-graph" viewBox="0 0 500 290" role="img">
        <title>Two-dimensional tactical pattern and ability relationships</title>
        {edges.map((edge) => {
          const from = positions.get(edge.source);
          const to = positions.get(edge.target);
          return from && to ? (
            <line
              key={`${edge.type}:${edge.source}:${edge.target}`}
              x1={from.x}
              y1={from.y}
              x2={to.x}
              y2={to.y}
              className={`fallback-edge edge-${edge.type}`}
            />
          ) : null;
        })}
        {nodes.map((node) => {
          const point = positions.get(node.id);
          return point ? (
            <g
              key={node.id}
              className={node.type === 'pattern' ? 'fallback-pattern' : 'fallback-ability'}
            >
              <circle cx={point.x} cy={point.y} r={node.type === 'pattern' ? 8 : 5} />
              {relatedToSelected.has(node.id) && (
                <text x={point.x} y={point.y - 12} textAnchor="middle">
                  {node.label.length > 19 ? `${node.label.slice(0, 17)}…` : node.label}
                </text>
              )}
            </g>
          ) : null;
        })}
      </svg>
      <div className="fallback-node-list" aria-label="Select a tactical pattern">
        {patterns.map((node) => (
          <button
            className={selectedId === node.id ? 'fallback-node selected' : 'fallback-node'}
            key={node.id}
            type="button"
            onClick={() => onSelect(node.id)}
          >
            <span>{node.label}</span>
            <small>{node.round_support} rounds</small>
          </button>
        ))}
      </div>
      <p className="fallback-disclosure">
        2D accessible view · graph positions are illustrative, not map coordinates.
      </p>
    </div>
  );
}

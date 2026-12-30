import { Html, Line, OrbitControls, Sphere } from '@react-three/drei';
import { Canvas } from '@react-three/fiber';
import { Component, type ComponentRef, type ReactNode, useMemo, useRef, useState } from 'react';
import type { GenomeGraph, GraphNode } from '../api/genome';
import { Genome2D } from './Genome2D';

interface GenomeSceneProps {
  graph: GenomeGraph;
  selectedId: string;
  onSelect: (id: string) => void;
}

interface Point {
  x: number;
  y: number;
  z: number;
}

function nodePositions(nodes: GraphNode[]): Map<string, Point> {
  const patterns = nodes.filter((node) => node.type === 'pattern');
  const abilities = nodes.filter((node) => node.type === 'ability');
  const result = new Map<string, Point>();
  patterns.forEach((node, index) => {
    const progress = index / Math.max(patterns.length - 1, 1);
    const angle = progress * Math.PI * 4;
    const radius = 1.65;
    result.set(node.id, {
      x: Math.cos(angle) * radius,
      y: (progress - 0.5) * 4.2,
      z: Math.sin(angle) * radius,
    });
  });
  abilities.forEach((node, index) => {
    const angle = index * 2.399;
    result.set(node.id, {
      x: Math.cos(angle) * 0.85,
      y: (index / Math.max(abilities.length - 1, 1) - 0.5) * 3.2,
      z: Math.sin(angle) * 0.85,
    });
  });
  return result;
}

function GraphContents({ graph, selectedId, onSelect }: GenomeSceneProps) {
  const positions = useMemo(() => nodePositions(graph.nodes), [graph.nodes]);
  const [hoveredId, setHoveredId] = useState('');
  const relatedIds = useMemo(() => {
    const related = new Set([selectedId]);
    for (const edge of graph.edges) {
      if (edge.source === selectedId) related.add(edge.target);
      if (edge.target === selectedId) related.add(edge.source);
    }
    return related;
  }, [graph.edges, selectedId]);
  const helix = useMemo(
    () =>
      [0, 1].map((strand) =>
        Array.from({ length: 49 }, (_, index) => {
          const progress = index / 48;
          const angle = progress * Math.PI * 4 + strand * Math.PI;
          return [Math.cos(angle) * 1.65, (progress - 0.5) * 4.2, Math.sin(angle) * 1.65] as [
            number,
            number,
            number,
          ];
        }),
      ),
    [],
  );
  const patternPositions = graph.nodes
    .filter((node) => node.type === 'pattern')
    .map((node) => positions.get(node.id))
    .filter((point): point is Point => point !== undefined);

  return (
    <group rotation={[0.08, -0.22, 0]}>
      {helix.map((strand, index) => (
        <Line
          key={`helix-strand-${index}`}
          points={strand}
          color={index === 0 ? '#42e8ce' : '#7196b5'}
          transparent
          opacity={0.25}
          lineWidth={0.85}
        />
      ))}
      {patternPositions.map((point, index) => {
        const opposite: Point = { x: -point.x, y: point.y, z: -point.z };
        return (
          <Line
            key={`helix-rung-${index}`}
            points={[
              [point.x, point.y, point.z],
              [opposite.x, opposite.y, opposite.z],
            ]}
            color="#9bc0d0"
            transparent
            opacity={0.16}
            lineWidth={0.55}
          />
        );
      })}
      {graph.edges.map((edge) => {
        const from = positions.get(edge.source);
        const to = positions.get(edge.target);
        if (!from || !to) return null;
        const color = edge.type === 'extends' ? '#ffb454' : '#42e8ce';
        const isRelated = relatedIds.has(edge.source) && relatedIds.has(edge.target);
        return (
          <Line
            key={`${edge.type}:${edge.source}:${edge.target}`}
            points={[
              [from.x, from.y, from.z],
              [to.x, to.y, to.z],
            ]}
            color={color}
            transparent
            opacity={
              selectedId
                ? isRelated
                  ? 0.72
                  : 0.055
                : edge.type === 'pattern_ability'
                  ? 0.38
                  : 0.16
            }
            lineWidth={isRelated && selectedId ? 1.25 : edge.type === 'extends' ? 1 : 0.65}
          />
        );
      })}
      {graph.nodes.map((node) => {
        const point = positions.get(node.id);
        if (!point) return null;
        const isSelected = node.id === selectedId;
        const isPattern = node.type === 'pattern';
        const isRelated = relatedIds.has(node.id);
        const isHovered = hoveredId === node.id;
        return (
          <group key={node.id} position={[point.x, point.y, point.z]}>
            <Sphere
              args={[isPattern ? (isSelected ? 0.23 : 0.17) : 0.1, 24, 24]}
              onClick={(event) => {
                event.stopPropagation();
                if (isPattern) onSelect(node.id);
              }}
              onPointerOver={(event) => {
                event.stopPropagation();
                setHoveredId(node.id);
              }}
              onPointerOut={() => setHoveredId('')}
            >
              <meshStandardMaterial
                color={isSelected ? '#ffb454' : isPattern ? '#42e8ce' : '#83a2bf'}
                emissive={isSelected ? '#ff9d42' : isPattern ? '#078f88' : '#20394d'}
                emissiveIntensity={isSelected ? 0.8 : isRelated ? 0.5 : 0.18}
                roughness={0.32}
                metalness={0.45}
                transparent
                opacity={selectedId && !isRelated ? 0.34 : 1}
              />
            </Sphere>
            <mesh scale={isSelected ? 1.65 : 1.25}>
              <sphereGeometry args={[isPattern ? 0.17 : 0.1, 16, 16]} />
              <meshBasicMaterial
                color={isSelected ? '#ffb454' : isPattern ? '#42e8ce' : '#83a2bf'}
                transparent
                opacity={isSelected ? 0.09 : 0.045}
              />
            </mesh>
            {(isSelected || isHovered || (!isPattern && relatedIds.has(node.id))) && (
              <Html center distanceFactor={9} position={[0, isPattern ? 0.35 : 0.22, 0]}>
                <span className={isSelected ? 'scene-label selected' : 'scene-label'}>
                  {node.label.length > 26 ? `${node.label.slice(0, 24)}…` : node.label}
                </span>
              </Html>
            )}
          </group>
        );
      })}
    </group>
  );
}

class SceneErrorBoundary extends Component<
  { children: ReactNode; fallback: ReactNode },
  { failed: boolean }
> {
  state = { failed: false };

  static getDerivedStateFromError(): { failed: boolean } {
    return { failed: true };
  }

  render() {
    return this.state.failed ? this.props.fallback : this.props.children;
  }
}

export function GenomeScene({ graph, selectedId, onSelect }: GenomeSceneProps) {
  const controlsRef = useRef<ComponentRef<typeof OrbitControls>>(null);
  const viewportRef = useRef<HTMLDivElement>(null);
  const [twoDimensional, setTwoDimensional] = useState(false);
  const patterns = graph.nodes.filter((node) => node.type === 'pattern');
  const fallback = (
    <Genome2D nodes={graph.nodes} edges={graph.edges} selectedId={selectedId} onSelect={onSelect} />
  );
  const webglAvailable =
    typeof window !== 'undefined' && typeof window.WebGLRenderingContext !== 'undefined';
  const reducedMotion =
    typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const resetCamera = () => {
    const controls = controlsRef.current;
    if (!controls) return;
    const enableDamping = controls.enableDamping;
    controls.enableDamping = false;
    controls.reset();
    controls.reset();
    controls.enableDamping = enableDamping;
  };

  return (
    <div className="scene-frame" ref={viewportRef}>
      {webglAvailable && !twoDimensional ? (
        <SceneErrorBoundary fallback={fallback}>
          <Canvas
            aria-label="Interactive three-dimensional tactical pattern graph"
            camera={{ position: [0, 0.2, 7.3], fov: 43 }}
            dpr={[1, 1.5]}
            gl={{ antialias: true, alpha: true }}
          >
            <ambientLight intensity={0.8} />
            <directionalLight position={[4, 5, 6]} intensity={1.7} color="#e8f4ff" />
            <pointLight position={[-3, 0, 2]} intensity={1.4} color="#42e8ce" />
            <pointLight position={[2, -3, -2]} intensity={0.8} color="#ffb454" />
            <GraphContents graph={graph} selectedId={selectedId} onSelect={onSelect} />
            <OrbitControls
              ref={controlsRef}
              makeDefault
              enableDamping
              autoRotate={!reducedMotion}
              autoRotateSpeed={0.22}
              enablePan
              dampingFactor={0.075}
              minDistance={3.5}
              maxDistance={13}
              minPolarAngle={0.2}
              maxPolarAngle={Math.PI - 0.2}
            />
          </Canvas>
        </SceneErrorBoundary>
      ) : (
        fallback
      )}
      {webglAvailable && (
        <div className="scene-tools" role="group" aria-label="Genome camera controls">
          {!twoDimensional && (
            <button type="button" aria-label="Reset camera" onClick={resetCamera}>
              <span aria-hidden="true">⌂</span> Reset
            </button>
          )}
          <button
            type="button"
            aria-label={
              twoDimensional
                ? 'Switch to three-dimensional genome view'
                : 'Switch to two-dimensional genome view'
            }
            aria-pressed={twoDimensional}
            onClick={() => setTwoDimensional((current) => !current)}
          >
            {twoDimensional ? '3D View' : '2D View'}
          </button>
          {!twoDimensional && (
            <button
              type="button"
              aria-label="Toggle fullscreen genome view"
              onClick={() => {
                if (!document.fullscreenElement) void viewportRef.current?.requestFullscreen();
                else void document.exitFullscreen();
              }}
            >
              <span aria-hidden="true">⛶</span> Expand
            </button>
          )}
        </div>
      )}
      <div className="scene-key" aria-label="Graph legend">
        <span>
          <i className="key-dot pattern-dot" /> Recurring pattern
        </span>
        <span>
          <i className="key-dot ability-dot" /> Ability event
        </span>
        <span>
          <i className="key-line" /> Related sequence
        </span>
      </div>
      {!patterns.length && (
        <span className="scene-empty-tag">No qualifying patterns in this filter</span>
      )}
    </div>
  );
}

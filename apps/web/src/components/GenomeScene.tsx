import { Html, Line, OrbitControls, Sphere } from '@react-three/drei';
import { Canvas } from '@react-three/fiber';
import { Component, type ComponentRef, type ReactNode, useMemo, useRef } from 'react';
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
    const angle = (index / Math.max(patterns.length, 1)) * Math.PI * 2;
    const radius = 2.45 + (index % 2) * 0.3;
    result.set(node.id, {
      x: Math.cos(angle) * radius,
      y: Math.sin(index * 0.8) * 0.9,
      z: Math.sin(angle) * radius,
    });
  });
  abilities.forEach((node, index) => {
    const angle = (index / Math.max(abilities.length, 1)) * Math.PI * 2;
    result.set(node.id, {
      x: Math.cos(angle) * 1.15,
      y: Math.sin(angle * 2) * 0.35,
      z: Math.sin(angle) * 1.15,
    });
  });
  return result;
}

function GraphContents({ graph, selectedId, onSelect }: GenomeSceneProps) {
  const positions = useMemo(() => nodePositions(graph.nodes), [graph.nodes]);

  return (
    <group rotation={[0.08, -0.22, 0]}>
      <mesh rotation={[Math.PI / 2, 0, 0]}>
        <torusGeometry args={[1.45, 0.008, 6, 96]} />
        <meshBasicMaterial color="#42e8ce" transparent opacity={0.28} />
      </mesh>
      {graph.edges.map((edge) => {
        const from = positions.get(edge.source);
        const to = positions.get(edge.target);
        if (!from || !to) return null;
        const color = edge.type === 'extends' ? '#ffb454' : '#42e8ce';
        return (
          <Line
            key={`${edge.type}:${edge.source}:${edge.target}`}
            points={[
              [from.x, from.y, from.z],
              [to.x, to.y, to.z],
            ]}
            color={color}
            transparent
            opacity={edge.type === 'pattern_ability' ? 0.42 : 0.2}
            lineWidth={edge.type === 'extends' ? 1.1 : 0.7}
          />
        );
      })}
      {graph.nodes.map((node) => {
        const point = positions.get(node.id);
        if (!point) return null;
        const isSelected = node.id === selectedId;
        const isPattern = node.type === 'pattern';
        return (
          <group key={node.id} position={[point.x, point.y, point.z]}>
            <Sphere
              args={[isPattern ? (isSelected ? 0.23 : 0.17) : 0.1, 24, 24]}
              onClick={(event) => {
                event.stopPropagation();
                if (isPattern) onSelect(node.id);
              }}
            >
              <meshStandardMaterial
                color={isSelected ? '#ffb454' : isPattern ? '#42e8ce' : '#83a2bf'}
                emissive={isSelected ? '#ff9d42' : isPattern ? '#078f88' : '#20394d'}
                emissiveIntensity={isSelected ? 0.8 : 0.55}
                roughness={0.32}
                metalness={0.45}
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
            {(isSelected || !isPattern) && (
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
  const patterns = graph.nodes.filter((node) => node.type === 'pattern');
  const fallback = (
    <Genome2D nodes={graph.nodes} edges={graph.edges} selectedId={selectedId} onSelect={onSelect} />
  );
  const webglAvailable =
    typeof window !== 'undefined' && typeof window.WebGLRenderingContext !== 'undefined';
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
      {webglAvailable ? (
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
          <button type="button" aria-label="Reset camera" onClick={resetCamera}>
            <span aria-hidden="true">⌂</span> Reset
          </button>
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

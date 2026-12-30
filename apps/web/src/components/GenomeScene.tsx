import { Line, OrbitControls, Sphere } from '@react-three/drei';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import {
  Component,
  type ComponentRef,
  type ReactNode,
  type RefObject,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import type { Camera } from 'three';
import type { EvidenceEvent, GenomeGraph } from '../api/genome';
import { Genome2D } from './Genome2D';

interface GenomeSceneProps {
  graph: GenomeGraph;
  selectedId: string;
  onSelect: (id: string) => void;
  pulseEvents?: EvidenceEvent[];
}

interface Point {
  x: number;
  y: number;
  z: number;
}

function timelineY(seconds: number | null | undefined, index: number, count: number): number {
  if (seconds === null || seconds === undefined || !Number.isFinite(seconds)) {
    return 2.45 - (index / Math.max(1, count - 1)) * 4.9;
  }
  return 2.45 - (Math.max(0, Math.min(70, seconds)) / 70) * 4.9;
}

function playerPoint(name: string, y: number, playerAngles: Map<string, number>): Point {
  const angle = (playerAngles.get(name) ?? 0) + y * 0.09;
  return { x: Math.cos(angle) * 2.15, y, z: Math.sin(angle) * 2.15 };
}

function GraphContents({ graph, selectedId, onSelect, pulseEvents = [] }: GenomeSceneProps) {
  const patternNodes = graph.nodes.filter((node) => node.type === 'pattern');
  const abilityNodes = graph.nodes.filter((node) => node.type === 'ability');
  const players = [...new Set(patternNodes.flatMap((node) => node.players ?? []))];
  const strandNames = players.length ? players : ['Player strand 1', 'Player strand 2'];
  const playerKey = strandNames.join('|');
  const playerAngles = useMemo(() => {
    const names = playerKey ? playerKey.split('|') : [];
    return new Map<string, number>(
      names.map((name, index) => [name, (index / names.length) * Math.PI * 2]),
    );
  }, [playerKey]);
  const positions = new Map<string, Point>();
  patternNodes.forEach((node, index) => {
    const y = timelineY(node.median_start_seconds, index, patternNodes.length);
    const names = node.players?.length ? node.players : strandNames.slice(0, 2);
    const points = names.map((name) => playerPoint(name, y, playerAngles));
    positions.set(node.id, {
      x: points.reduce((sum, point) => sum + point.x, 0) / points.length,
      y,
      z: points.reduce((sum, point) => sum + point.z, 0) / points.length,
    });
  });
  abilityNodes.forEach((node, index) => {
    const related = graph.edges
      .filter((edge) => edge.target === node.id || edge.source === node.id)
      .map((edge) => positions.get(edge.source === node.id ? edge.target : edge.source))
      .filter((point): point is Point => point !== undefined);
    const y = related.length
      ? related.reduce((sum, point) => sum + point.y, 0) / related.length
      : timelineY(null, index, abilityNodes.length);
    const angle = index * 2.399;
    positions.set(node.id, { x: Math.cos(angle) * 0.75, y, z: Math.sin(angle) * 0.75 });
  });
  const relatedIds = new Set<string>([selectedId]);
  for (const edge of graph.edges) {
    if (edge.source === selectedId) relatedIds.add(edge.target);
    if (edge.target === selectedId) relatedIds.add(edge.source);
  }
  const strands = strandNames.map((name) => ({
    name,
    points: Array.from({ length: 41 }, (_, index) => {
      const y = 2.45 - (index / 40) * 4.9;
      const point = playerPoint(name, y, playerAngles);
      return [point.x, point.y, point.z] as [number, number, number];
    }),
  }));
  const pulseGroups: EvidenceEvent[][] = [];
  for (const event of [...pulseEvents].sort(
    (left, right) => left.offset_seconds - right.offset_seconds,
  )) {
    const currentGroup = pulseGroups[pulseGroups.length - 1];
    if (!currentGroup || event.offset_seconds - currentGroup[0].offset_seconds > 1) {
      pulseGroups.push([event]);
    } else {
      currentGroup.push(event);
    }
  }
  const pulsePath = pulseGroups.map((events) => {
    const points = events.map((event) => {
      const y = timelineY(event.offset_seconds, 0, 1);
      return playerPoint(event.player_name, y, playerAngles);
    });
    return {
      x: points.reduce((sum, point) => sum + point.x, 0) / points.length,
      y: points.reduce((sum, point) => sum + point.y, 0) / points.length,
      z: points.reduce((sum, point) => sum + point.z, 0) / points.length,
      offset: Math.min(...events.map((event) => event.offset_seconds)),
    };
  });
  const selected = patternNodes.find((node) => node.id === selectedId);

  return (
    <group rotation={[0.04, -0.12, 0]}>
      {strands.map((strand, index) => (
        <group key={strand.name}>
          <Line
            points={strand.points}
            color={index % 2 ? '#7b9fbb' : '#42e8ce'}
            transparent
            opacity={0.55}
            lineWidth={1.15}
          />
        </group>
      ))}
      {[0, 20, 40, 60].map((seconds) => {
        const y = timelineY(seconds, 0, 1);
        return (
          <group key={`clock-${seconds}`}>
            <Line
              points={[
                [-2.2, y, 0],
                [2.2, y, 0],
              ]}
              color="#9bb3c4"
              transparent
              opacity={0.1}
              lineWidth={0.5}
            />
          </group>
        );
      })}
      {patternNodes.map((node) => {
        const y = positions.get(node.id)?.y ?? 0;
        const names = node.players?.length ? node.players : strandNames.slice(0, 2);
        const rungPoints = names.map((name) => playerPoint(name, y, playerAngles));
        const isSelected = node.id === selectedId;
        const support = Math.max(0.2, Math.min(1, node.round_support / 20));
        return (
          <group key={node.id}>
            <Line
              points={rungPoints.map((point) => [point.x, point.y, point.z])}
              color={isSelected ? '#ffb454' : '#42e8ce'}
              transparent
              opacity={isSelected ? 0.95 : 0.22 + support * 0.48}
              lineWidth={isSelected ? 2.2 : 0.7 + support * 1.15}
            />
            <Sphere
              args={[isSelected ? 0.13 : 0.085 + support * 0.045, 20, 20]}
              position={[positions.get(node.id)?.x ?? 0, y, positions.get(node.id)?.z ?? 0]}
              onClick={(event) => {
                event.stopPropagation();
                onSelect(node.id);
              }}
            >
              <meshStandardMaterial
                color={isSelected ? '#ffb454' : '#42e8ce'}
                emissive={isSelected ? '#ff943b' : '#078f88'}
                emissiveIntensity={isSelected ? 0.8 : 0.45}
                metalness={0.45}
                roughness={0.28}
              />
            </Sphere>
          </group>
        );
      })}
      {graph.edges.map((edge) => {
        if (edge.type === 'pattern_ability') return null;
        const from = positions.get(edge.source);
        const to = positions.get(edge.target);
        if (!from || !to) return null;
        return (
          <Line
            key={`${edge.type}:${edge.source}:${edge.target}`}
            points={[
              [from.x, from.y, from.z],
              [to.x, to.y, to.z],
            ]}
            color="#ffb454"
            transparent
            opacity={relatedIds.has(edge.source) && relatedIds.has(edge.target) ? 0.55 : 0.08}
            lineWidth={0.7}
          />
        );
      })}
      {graph.edges
        .filter((edge) => edge.type === 'pattern_ability')
        .map((edge) => {
          const from = positions.get(edge.source);
          const to = positions.get(edge.target);
          if (!from || !to) return null;
          return (
            <Line
              key={`${edge.source}:${edge.target}`}
              points={[
                [from.x, from.y, from.z],
                [to.x, to.y, to.z],
              ]}
              color="#79a2b9"
              transparent
              opacity={edge.source === selectedId ? 0.32 : 0.1}
              lineWidth={0.45}
            />
          );
        })}
      {graph.nodes
        .filter((node) => node.type === 'ability')
        .map((node) => {
          const point = positions.get(node.id);
          if (!point) return null;
          const highlighted = graph.edges.some(
            (edge) =>
              edge.type === 'pattern_ability' &&
              edge.source === selectedId &&
              edge.target === node.id,
          );
          return (
            <group key={node.id} position={[point.x, point.y, point.z]}>
              <Sphere args={[highlighted ? 0.075 : 0.045, 12, 12]}>
                <meshBasicMaterial
                  color={highlighted ? '#ffb454' : '#8aa8bd'}
                  transparent
                  opacity={highlighted ? 0.95 : 0.45}
                />
              </Sphere>
            </group>
          );
        })}
      {selected && pulsePath.length > 0 && <SequencePulse points={pulsePath} />}
    </group>
  );
}

function SequencePulse({ points }: { points: Array<Point & { offset: number }> }) {
  const meshRef = useRef<ComponentRef<typeof Sphere>>(null);
  const span = Math.max(0.001, points[points.length - 1].offset - points[0].offset);
  useFrame(({ clock }) => {
    const mesh = meshRef.current;
    if (!mesh) return;
    if (points.length === 1) {
      const pulse = 0.9 + (Math.sin(clock.getElapsedTime() * 2.8) + 1) * 0.22;
      mesh.position.set(points[0].x, points[0].y, points[0].z);
      mesh.scale.setScalar(pulse);
      return;
    }
    const progress = (clock.getElapsedTime() % 3.5) / 3.5;
    const offset = points[0].offset + progress * span;
    let index = 0;
    while (index < points.length - 2 && points[index + 1].offset < offset) index += 1;
    const left = points[index];
    const right = points[index + 1];
    const duration = Math.max(0.001, right.offset - left.offset);
    const fraction = Math.max(0, Math.min(1, (offset - left.offset) / duration));
    mesh.position.set(
      left.x + (right.x - left.x) * fraction,
      left.y + (right.y - left.y) * fraction,
      left.z + (right.z - left.z) * fraction,
    );
  });
  return (
    <Sphere ref={meshRef} args={[0.075, 16, 16]}>
      <meshBasicMaterial color="#fff3d3" toneMapped={false} />
    </Sphere>
  );
}

function CameraFocus({
  selectedId,
  point,
  controlsRef,
  resetEpoch,
}: {
  selectedId: string;
  point: Point | undefined;
  controlsRef: RefObject<ComponentRef<typeof OrbitControls> | null>;
  resetEpoch: number;
}) {
  const { camera } = useThree();
  const lastSelected = useRef('');
  const lastReset = useRef(resetEpoch);
  const focusEnabled = useRef(false);
  useEffect(() => {
    if (resetEpoch !== lastReset.current) {
      focusEnabled.current = false;
      lastReset.current = resetEpoch;
    } else if (selectedId && selectedId !== lastSelected.current) {
      focusEnabled.current = true;
    }
    lastSelected.current = selectedId;
  }, [resetEpoch, selectedId]);
  useFrame((_, delta) => {
    const controls = controlsRef.current;
    if (!controls || !point || !focusEnabled.current) return;
    const factor = 1 - Math.exp(-delta * 2.6);
    if (moveCameraFocus(camera, controls, point, factor)) {
      focusEnabled.current = false;
    }
  });
  return null;
}

function moveCameraFocus(
  camera: Camera,
  controls: ComponentRef<typeof OrbitControls>,
  point: Point,
  factor: number,
): boolean {
  const dx = (point.x - controls.target.x) * factor;
  const dy = (point.y - controls.target.y) * factor;
  const dz = (point.z - controls.target.z) * factor;
  camera.position.x += dx;
  camera.position.y += dy;
  camera.position.z += dz;
  controls.target.x += dx;
  controls.target.y += dy;
  controls.target.z += dz;
  controls.update();
  return (
    Math.abs(point.x - controls.target.x) +
      Math.abs(point.y - controls.target.y) +
      Math.abs(point.z - controls.target.z) <
    0.03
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

export function GenomeScene({ graph, selectedId, onSelect, pulseEvents = [] }: GenomeSceneProps) {
  const controlsRef = useRef<ComponentRef<typeof OrbitControls>>(null);
  const viewportRef = useRef<HTMLDivElement>(null);
  const [resetEpoch, setResetEpoch] = useState(0);
  const [twoDimensional, setTwoDimensional] = useState(false);
  const patterns = graph.nodes.filter((node) => node.type === 'pattern');
  const strandNames = [...new Set(patterns.flatMap((node) => node.players ?? []))];
  const selectedPattern = patterns.find((node) => node.id === selectedId);
  const focusPoint = selectedPattern
    ? { x: 0, y: timelineY(selectedPattern.median_start_seconds, 0, 1), z: 0 }
    : undefined;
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
    setResetEpoch((current) => current + 1);
    const enableDamping = controls.enableDamping;
    controls.enableDamping = false;
    controls.reset();
    controls.enableDamping = enableDamping;
  };

  return (
    <div className="scene-frame" ref={viewportRef}>
      {webglAvailable && (
        <>
          <div
            className={twoDimensional ? 'scene-3d-layer scene-3d-hidden' : 'scene-3d-layer'}
            aria-hidden={twoDimensional}
          >
            <SceneErrorBoundary fallback={fallback}>
              <Canvas
                aria-label="Interactive three-dimensional tactical pattern graph"
                camera={{ position: [0, 0.2, 7.3], fov: 43 }}
                dpr={[1, 1.5]}
                frameloop={twoDimensional ? 'never' : 'always'}
                gl={{ antialias: true, alpha: true }}
              >
                <ambientLight intensity={0.8} />
                <directionalLight position={[4, 5, 6]} intensity={1.7} color="#e8f4ff" />
                <pointLight position={[-3, 0, 2]} intensity={1.4} color="#42e8ce" />
                <pointLight position={[2, -3, -2]} intensity={0.8} color="#ffb454" />
                <GraphContents
                  graph={graph}
                  selectedId={selectedId}
                  onSelect={onSelect}
                  pulseEvents={reducedMotion ? [] : pulseEvents}
                />
                <CameraFocus
                  controlsRef={controlsRef}
                  point={focusPoint}
                  resetEpoch={resetEpoch}
                  selectedId={selectedId}
                />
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
          </div>
          {twoDimensional && fallback}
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
        </>
      )}
      {!webglAvailable && fallback}
      {webglAvailable && !twoDimensional && (
        <>
          <div className="scene-player-key" aria-label="Player strands in this filtered graph">
            <span className="scene-overlay-title">PLAYER STRANDS</span>
            {strandNames.map((name, index) => (
              <span className={index % 2 ? 'cool' : 'teal'} key={name}>
                {name}
              </span>
            ))}
          </div>
          <div className="scene-time-ticks" aria-label="Round clock in seconds">
            {[0, 20, 40, 60].map((seconds) => (
              <span key={seconds}>{seconds}s</span>
            ))}
          </div>
        </>
      )}
      {!twoDimensional && (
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
      )}
      {!patterns.length && (
        <span className="scene-empty-tag">No qualifying patterns in this filter</span>
      )}
    </div>
  );
}

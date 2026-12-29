import { Icosahedron, Line, OrbitControls, Sphere } from '@react-three/drei';
import { Canvas } from '@react-three/fiber';
import { Component, type ComponentRef, type ReactNode, useRef } from 'react';
import { Vector3 } from 'three';

const verticalAxis = new Vector3(0, 1, 0);

const nodes: [number, number, number][] = [
  [-2.1, 0.65, 0],
  [1.9, 0.95, -0.5],
  [1.25, -1.35, 0.75],
  [-1.4, -1.2, -0.65],
];

function GenomeSeed() {
  return (
    <group>
      <Icosahedron args={[0.92, 1]}>
        <meshStandardMaterial color="#42e8ce" roughness={0.34} metalness={0.42} wireframe />
      </Icosahedron>
      <Sphere args={[0.16, 20, 20]}>
        <meshStandardMaterial color="#e8f4ff" emissive="#42e8ce" emissiveIntensity={0.35} />
      </Sphere>
      {nodes.map((position, index) => (
        <group key={position.join(',')}>
          <Line
            points={[[0, 0, 0], position]}
            color={index === 1 ? '#ffb454' : '#7196b5'}
            transparent
            opacity={0.72}
            lineWidth={1}
          />
          <Sphere args={[0.1, 16, 16]} position={position}>
            <meshStandardMaterial color={index === 1 ? '#ffb454' : '#7196b5'} roughness={0.5} />
          </Sphere>
        </group>
      ))}
    </group>
  );
}

function SceneFallback() {
  return (
    <div className="scene-fallback" role="img" aria-label="Static geometric scene diagram">
      <span className="fallback-node fallback-node-center" />
      <span className="fallback-link fallback-link-one" />
      <span className="fallback-link fallback-link-two" />
      <span className="fallback-node fallback-node-one" />
      <span className="fallback-node fallback-node-two" />
      <p>Interactive 3D is unavailable in this browser. Static scene shown instead.</p>
    </div>
  );
}

class SceneErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError(): { failed: boolean } {
    return { failed: true };
  }

  render() {
    return this.state.failed ? <SceneFallback /> : this.props.children;
  }
}

export function TacticalScene() {
  const controlsRef = useRef<ComponentRef<typeof OrbitControls>>(null);
  const rotateView = (direction: 1 | -1) => {
    const controls = controlsRef.current;
    if (!controls) return;

    const offset = controls.object.position.clone().sub(controls.target);
    offset.applyAxisAngle(verticalAxis, direction * (Math.PI / 8));
    controls.object.position.copy(controls.target).add(offset);
    controls.update();
  };

  return (
    <SceneErrorBoundary>
      <div className="scene-stage">
        <Canvas
          aria-label="Interactive abstract geometric network; drag to orbit and scroll to zoom"
          camera={{ position: [0, 0.3, 5.2], fov: 42 }}
          dpr={[1, 1.5]}
          gl={{ antialias: true, alpha: true }}
        >
          <ambientLight intensity={1.15} />
          <directionalLight position={[3, 4, 5]} intensity={2} color="#e8f4ff" />
          <pointLight position={[-3, -2, 1]} intensity={1.2} color="#42e8ce" />
          <GenomeSeed />
          <OrbitControls
            ref={controlsRef}
            makeDefault
            enableDamping
            dampingFactor={0.08}
            minDistance={3.5}
            maxDistance={8}
            minPolarAngle={0.35}
            maxPolarAngle={Math.PI - 0.35}
          />
        </Canvas>
        <div className="scene-controls" role="group" aria-label="Scene camera controls">
          <button type="button" aria-label="Rotate scene left" onClick={() => rotateView(1)}>
            ←
          </button>
          <button type="button" aria-label="Rotate scene right" onClick={() => rotateView(-1)}>
            →
          </button>
          <button type="button" onClick={() => controlsRef.current?.reset()}>
            Reset view
          </button>
        </div>
      </div>
    </SceneErrorBoundary>
  );
}

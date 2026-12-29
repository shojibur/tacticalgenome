import { useEffect, useState } from 'react';
import { checkApiHealth, type HealthState } from './api/health';
import { TacticalScene } from './components/TacticalScene';

const healthText: Record<HealthState, string> = {
  checking: 'Checking local API',
  available: 'API online',
  unavailable: 'API unavailable',
};

function App() {
  const [health, setHealth] = useState<HealthState>('checking');

  useEffect(() => {
    void checkApiHealth().then(setHealth);
  }, []);

  return (
    <main className="command-center">
      <header className="topbar">
        <a className="brand" href="#overview" aria-label="TacticalGenome home">
          <span className="brand-mark" aria-hidden="true">
            TG
          </span>
          <span>TacticalGenome</span>
        </a>
        <div className="topbar-meta">
          <span className={`health-indicator health-${health}`} role="status" aria-live="polite">
            <span className="health-dot" aria-hidden="true" />
            {healthText[health]}
          </span>
          <span className="build-tag">S00 · FOUNDATION</span>
        </div>
      </header>

      <section className="hero" id="overview" aria-labelledby="page-title">
        <div className="hero-copy">
          <p className="eyebrow">
            <span /> TACTICAL INTELLIGENCE / EARLY ACCESS
          </p>
          <h1 id="page-title">
            Decode the DNA
            <br />
            of team strategy.
          </h1>
          <p className="hero-description">
            A foundation for evidence-first VALORANT scouting. This scene is a rendering check, not
            match data or a tactical discovery.
          </p>
          <div className="capability-list" aria-label="Foundation capabilities">
            <span>
              <i aria-hidden="true">01</i> Local API connection
            </span>
            <span>
              <i aria-hidden="true">02</i> Interactive 3D controls
            </span>
            <span>
              <i aria-hidden="true">03</i> No match data loaded
            </span>
          </div>
        </div>

        <div className="scene-panel" aria-labelledby="scene-title">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">RENDERING CAPABILITY CHECK</p>
              <h2 id="scene-title">Geometric signal</h2>
            </div>
            <span className="panel-index">01 / 01</span>
          </div>
          <div className="scene-viewport">
            <TacticalScene />
            <span className="scene-coordinates" aria-hidden="true">
              X + Y + Z / ORBIT
            </span>
          </div>
          <div className="scene-caption">
            <span>Drag to orbit · Scroll to zoom · Camera buttons work by keyboard</span>
            <span className="synthetic-label">
              <span /> SYNTHETIC GEOMETRY
            </span>
          </div>
        </div>
      </section>

      <footer className="status-footer">
        <span>TACTICALGENOME / S00</span>
        <span>Observed events, inferences, and synthetic visuals will be labeled separately.</span>
      </footer>
    </main>
  );
}

export default App;

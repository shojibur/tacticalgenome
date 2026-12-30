import { useState } from 'react';
import type { Occurrence, PatternEvidence, Position } from '../api/genome';
import { Timeline } from './Timeline';

interface EvidenceInspectorProps {
  evidence: PatternEvidence | null;
  loading: boolean;
}

function PositionSamples({ occurrence }: { occurrence: Occurrence }) {
  const samples = occurrence.events.filter((event) => event.position !== null);
  if (!samples.length) {
    return (
      <div className="position-empty">
        <span className="position-crosshair" aria-hidden="true">
          ＋
        </span>
        <span>No interpolated position was recorded for these events.</span>
      </div>
    );
  }
  const xs = samples.map((event) => (event.position as Position).x);
  const ys = samples.map((event) => (event.position as Position).y);
  const minX = Math.min(...xs);
  const maxX = Math.max(...xs);
  const minY = Math.min(...ys);
  const maxY = Math.max(...ys);
  const project = (value: number, min: number, max: number) =>
    16 + ((value - min) / Math.max(max - min, 1)) * 68;

  return (
    <div className="position-samples">
      <svg
        viewBox="0 0 100 100"
        role="img"
        aria-label="Individual interpolated caster positions, not a movement path"
      >
        <title>Individual ability-cast positions from the interpolated supplement</title>
        <path d="M16 84H84M16 84V16" className="position-axis" />
        {samples.map((event, index) => {
          const position = event.position as Position;
          return (
            <g key={event.event_id}>
              <circle
                cx={project(position.x, minX, maxX)}
                cy={84 - (project(position.y, minY, maxY) - 16)}
                r="3.2"
                className={
                  index % 2 === 0 ? 'position-point point-cyan' : 'position-point point-amber'
                }
              >
                <title>
                  {event.player_name} · {event.ability} ·{' '}
                  {event.position_quality ?? 'quality unknown'}
                </title>
              </circle>
            </g>
          );
        })}
      </svg>
      <div className="position-readout">
        {samples.map((event) => (
          <div className="position-row" key={event.event_id}>
            <span className="position-dot" />
            <span>{event.player_name}</span>
            <strong>
              {event.position?.x.toFixed(0)}, {event.position?.y.toFixed(0)}
            </strong>
            <small>{event.position_quality ?? 'quality unknown'}</small>
          </div>
        ))}
      </div>
      <p className="position-disclaimer">
        Interpolated caster position · individual event samples only · not an ability landing point
      </p>
    </div>
  );
}

export function EvidenceInspector({ evidence, loading }: EvidenceInspectorProps) {
  const [occurrenceId, setOccurrenceId] = useState('');

  if (loading) {
    return (
      <aside className="inspector-panel loading-panel" aria-live="polite">
        Loading local evidence…
      </aside>
    );
  }
  if (!evidence) {
    return (
      <aside className="inspector-panel empty-inspector">
        <span className="eyebrow">EVIDENCE INSPECTOR</span>
        <div className="empty-inspector-mark" aria-hidden="true">
          ⌁
        </div>
        <h2>Select a genome pattern</h2>
        <p>Choose an amber or teal pattern node to inspect its historical supporting rounds.</p>
      </aside>
    );
  }

  const occurrence =
    evidence.occurrences.find((item) => item.id === occurrenceId) ?? evidence.occurrences[0];
  return (
    <aside className="inspector-panel" aria-label="Selected pattern evidence">
      <div className="inspector-title-row">
        <div>
          <span className="eyebrow">EVIDENCE INSPECTOR / 01</span>
          <h2>{evidence.pattern.label}</h2>
        </div>
        <span className="inspector-index">TG–{evidence.pattern.id.slice(-4).toUpperCase()}</span>
      </div>
      <p className="inspector-intro">
        Observed ability-event sequence. Temporal co-occurrence does not establish intent or
        causation.
      </p>
      <div className="evidence-metrics">
        <div>
          <span>ROUND SUPPORT</span>
          <strong>{evidence.filtered_round_support}</strong>
          <small>distinct rounds</small>
        </div>
        <div>
          <span>MATCH COVERAGE</span>
          <strong>{evidence.filtered_series_support}</strong>
          <small>independent series</small>
        </div>
        <div>
          <span>MEDIAN SPAN</span>
          <strong>
            {evidence.pattern.median_span_seconds.toFixed(1)}
            <i>s</i>
          </strong>
          <small>selected occurrences</small>
        </div>
      </div>

      {occurrence ? (
        <>
          <div className="occurrence-selector-wrap">
            <label htmlFor="occurrence-select">HISTORICAL OCCURRENCE</label>
            <select
              id="occurrence-select"
              value={occurrence.id}
              onChange={(event) => setOccurrenceId(event.target.value)}
            >
              {evidence.occurrences.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.series_label} · Round {item.round_number} · {item.map}
                </option>
              ))}
            </select>
          </div>
          <div className="occurrence-context">
            <div>
              <span>MAP / SIDE</span>
              <strong>{occurrence.map}</strong>
              <small>{occurrence.side}</small>
            </div>
            <div>
              <span>ROUND RESULT</span>
              <strong className={`outcome-${occurrence.outcome}`}>
                {occurrence.outcome === 'unknown'
                  ? 'Unknown'
                  : occurrence.outcome === 'win'
                    ? 'Won'
                    : 'Lost'}
              </strong>
              <small>observed round outcome</small>
            </div>
          </div>
          <Timeline key={occurrence.id} occurrence={occurrence} />
          <section className="position-section">
            <header className="inspector-section-heading">
              <div>
                <span className="eyebrow">SPATIAL EVIDENCE</span>
                <h3>Caster positions</h3>
              </div>
              <span className="position-source">SUPPLEMENT</span>
            </header>
            <PositionSamples occurrence={occurrence} />
          </section>
          <div className="evidence-source-row">
            <span className="source-led" />
            <span>
              {evidence.source === 'synthetic' ? 'SYNTHETIC TEST DATA' : 'LOCAL GRID DATA'}
            </span>
            <span>Series {occurrence.series_id}</span>
          </div>
        </>
      ) : (
        <div className="no-evidence">
          No historical occurrences match the current map and side filters.
        </div>
      )}
    </aside>
  );
}

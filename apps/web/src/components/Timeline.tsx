import { useMemo, useState } from 'react';
import type { Occurrence } from '../api/genome';

interface TimelineProps {
  occurrence: Occurrence;
}

export function Timeline({ occurrence }: TimelineProps) {
  const [cursor, setCursor] = useState(0);
  const start = occurrence.events[0]?.offset_seconds ?? 0;
  const span = Math.max(occurrence.span_seconds, 0.1);
  const relativeTimes = useMemo(
    () => occurrence.events.map((event) => Math.max(0, event.offset_seconds - start)),
    [occurrence.events, start],
  );
  const players = [...new Set(occurrence.events.map((event) => event.player_id))];

  const activeEventIndex = relativeTimes.reduce(
    (active, time, index) => (time <= cursor ? index : active),
    0,
  );
  const activeEvent = occurrence.events[activeEventIndex];

  return (
    <section className="timeline" aria-label="Interactive supporting event timeline">
      <header className="inspector-section-heading">
        <div>
          <span className="eyebrow">SEQUENCE CLOCK</span>
          <h3>Event timing</h3>
        </div>
        <span className="timeline-duration">{span.toFixed(2)}s total span</span>
      </header>
      <div className="timeline-lanes">
        {players.map((playerId) => {
          const events = occurrence.events
            .map((event, index) => ({ event, index }))
            .filter(({ event }) => event.player_id === playerId);
          return (
            <div className="timeline-lane" key={playerId}>
              <div className="timeline-player">
                <strong>{events[0]?.event.player_name ?? playerId}</strong>
                <span>{events[0]?.event.agent ?? 'Unknown agent'}</span>
              </div>
              <div className="timeline-track">
                <span className="track-rail" />
                {events.map(({ event, index }) => {
                  const position = (relativeTimes[index] / span) * 100;
                  const isActive = index === activeEventIndex;
                  return (
                    <button
                      className={isActive ? 'timeline-marker active' : 'timeline-marker'}
                      key={event.event_id}
                      style={{ left: `${Math.min(96, Math.max(4, position))}%` }}
                      type="button"
                      aria-label={`${event.player_name}: ${event.ability} at plus ${relativeTimes[index].toFixed(2)} seconds`}
                      title={`${event.ability} · +${relativeTimes[index].toFixed(2)}s`}
                      onClick={() => setCursor(relativeTimes[index])}
                    >
                      <span />
                    </button>
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>
      <label className="timeline-scrubber">
        <span>Playback position</span>
        <input
          aria-label="Scrub sequence timeline"
          max={span}
          min={0}
          step={0.05}
          type="range"
          value={Math.min(cursor, span)}
          onChange={(event) => setCursor(Number(event.target.value))}
        />
        <output>+{Math.min(cursor, span).toFixed(2)}s</output>
      </label>
      {activeEvent && (
        <div className="timeline-active-event" aria-live="polite">
          <span className="live-dot" />
          <div>
            <strong>{activeEvent.ability}</strong>
            <span>
              {activeEvent.player_name} · {activeEvent.slot}
            </span>
          </div>
          <small>+{relativeTimes[activeEventIndex].toFixed(2)}s</small>
        </div>
      )}
    </section>
  );
}

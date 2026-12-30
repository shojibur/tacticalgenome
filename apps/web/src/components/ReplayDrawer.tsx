import { useEffect, useState } from 'react';
import type { Occurrence, PatternEvidence } from '../api/genome';

interface ReplayDrawerProps {
  evidence: PatternEvidence | null;
  loading: boolean;
}

function outcomeLabel(occurrence: Occurrence): string {
  if (occurrence.outcome === 'win') return 'W';
  if (occurrence.outcome === 'loss') return 'L';
  return '—';
}

export function ReplayDrawer({ evidence, loading }: ReplayDrawerProps) {
  const [tab, setTab] = useState<'replay' | 'variations'>('replay');
  const [occurrenceId, setOccurrenceId] = useState('');
  const [playing, setPlaying] = useState(false);
  const [eventIndex, setEventIndex] = useState(0);
  const occurrences = evidence?.occurrences ?? [];
  const occurrence = occurrences.find((item) => item.id === occurrenceId) ?? occurrences[0];
  const events = [...(occurrence?.events ?? [])].sort(
    (left, right) => left.offset_seconds - right.offset_seconds,
  );
  const players = [...new Set(events.map((event) => event.player_name))];
  const firstOffset = events[0]?.offset_seconds ?? 0;
  const span = Math.max(
    0.1,
    (events[events.length - 1]?.offset_seconds ?? firstOffset) - firstOffset,
  );

  useEffect(() => {
    if (!playing || events.length < 2) return;
    const timer = window.setInterval(() => {
      setEventIndex((index) => (index + 1) % events.length);
    }, 850);
    return () => window.clearInterval(timer);
  }, [events.length, playing]);

  const selectOccurrence = (id: string) => {
    setOccurrenceId(id);
    setEventIndex(0);
    setPlaying(false);
  };

  return (
    <section aria-label="Pattern evidence and variation" className="coach-drawer">
      <header className="coach-drawer-header">
        <div>
          <span className="coach-kicker">ROUND ROOM / EVIDENCE</span>
          <h2>{evidence?.pattern.label ?? 'Supporting rounds'}</h2>
        </div>
        <div className="coach-tabs" role="tablist" aria-label="Evidence view">
          <button
            aria-selected={tab === 'replay'}
            onClick={() => setTab('replay')}
            role="tab"
            type="button"
          >
            Round replay
          </button>
          <button
            aria-selected={tab === 'variations'}
            onClick={() => setTab('variations')}
            role="tab"
            type="button"
          >
            Match variation
          </button>
        </div>
      </header>

      {loading ? (
        <p className="coach-drawer-empty" aria-live="polite">
          Loading supporting rounds…
        </p>
      ) : !evidence || !occurrences.length ? (
        <p className="coach-drawer-empty">Select a play with evidence to inspect its rounds.</p>
      ) : tab === 'replay' ? (
        <div className="coach-replay-layout">
          <div className="coach-round-index" aria-label="Supporting rounds">
            {occurrences.map((item, index) => (
              <button
                aria-pressed={item.id === occurrence?.id}
                className={item.id === occurrence?.id ? 'active' : ''}
                key={item.id}
                onClick={() => selectOccurrence(item.id)}
                type="button"
              >
                <span className="coach-round-number">
                  {String(item.round_number).padStart(2, '0')}
                </span>
                <span>
                  <strong>{item.series_label}</strong>
                  <small>
                    {item.map} · {item.side}
                  </small>
                </span>
                <i className={`coach-outcome outcome-${item.outcome}`}>{outcomeLabel(item)}</i>
                <span className="sr-only">supporting round {index + 1}</span>
              </button>
            ))}
          </div>
          <div className="coach-round-view">
            <div className="coach-round-summary">
              <div>
                <span className="coach-kicker">SELECTED EVIDENCE</span>
                <strong>
                  {occurrence?.series_label} / {occurrence?.map} / Round {occurrence?.round_number}
                </strong>
              </div>
              <span className={`coach-round-result outcome-${occurrence?.outcome}`}>
                {occurrence?.outcome === 'unknown' ? 'Outcome unknown' : occurrence?.outcome}
              </span>
            </div>
            <div className="coach-playback-controls">
              <button
                aria-label={playing ? 'Pause event sequence' : 'Play event sequence'}
                onClick={() => setPlaying((current) => !current)}
                type="button"
              >
                {playing ? 'Ⅱ Pause' : '▶ Play sequence'}
              </button>
              <button
                aria-label="Step to next event"
                disabled={!events.length}
                onClick={() => setEventIndex((index) => (index + 1) % Math.max(events.length, 1))}
                type="button"
              >
                Next event →
              </button>
              <span>{events.length} recorded ability events · timing relative to first event</span>
            </div>
            <div
              className="coach-event-timeline"
              role="img"
              aria-label="Recorded ability events by player and time"
            >
              {players.map((player) => (
                <div className="coach-player-lane" key={player}>
                  <strong>{player}</strong>
                  <div className="coach-lane-track">
                    {events
                      .filter((event) => event.player_name === player)
                      .map((event) => {
                        const index = events.findIndex(
                          (candidate) => candidate.event_id === event.event_id,
                        );
                        const left = Math.max(
                          0,
                          Math.min(96, ((event.offset_seconds - firstOffset) / span) * 92),
                        );
                        return (
                          <span
                            className={
                              index === eventIndex ? 'coach-event-mark current' : 'coach-event-mark'
                            }
                            key={event.event_id}
                            style={{ left: `${left}%` }}
                            title={`${event.ability} · ${event.offset_seconds.toFixed(1)} seconds`}
                          >
                            {event.ability}
                          </span>
                        );
                      })}
                  </div>
                </div>
              ))}
            </div>
            {events.some((event) => event.position) && (
              <div className="coach-position-note">
                <strong>Position samples are interpolated caster positions.</strong>
                <span>
                  They are individual event samples, not movement paths or ability landing points.
                </span>
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="coach-variation-view">
          <div className="coach-variation-heading">
            <span>Series context</span>
            <span>Supported rounds</span>
            <span>Typical sequence span</span>
            <span>Side</span>
          </div>
          {evidence.variations.map((variation) => (
            <div
              className="coach-variation-row"
              key={`${variation.series_id}:${variation.map}:${variation.side}`}
            >
              <strong>
                {variation.series_label}
                <small>{variation.map}</small>
              </strong>
              <span>{variation.round_support} rounds</span>
              <span>{variation.median_span_seconds.toFixed(1)}s median</span>
              <span>{variation.side}</span>
            </div>
          ))}
          <p>
            Timing ranges are descriptive across observed occurrences; co-occurrence does not
            establish intent or cause.
          </p>
        </div>
      )}
    </section>
  );
}

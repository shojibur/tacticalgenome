import type { PatternEvidence } from '../api/genome';

export function VariationPanel({ evidence }: { evidence: PatternEvidence | null }) {
  const variations = evidence?.variations ?? [];

  return (
    <section className="tg-variation" aria-label="Cross-match variation comparison">
      <header className="tg-section-heading">
        <div>
          <span className="tg-kicker">03 / EVOLUTION CHAMBER</span>
          <h2>Observed variations</h2>
        </div>
        <span className="tg-variation-count">{variations.length} match contexts</span>
      </header>
      {!variations.length ? (
        <p className="tg-variation-empty">
          Select a pattern with supporting occurrences to compare match contexts.
        </p>
      ) : (
        <div className="tg-variation-grid">
          {variations.map((variation, index) => {
            const maxOffset = Math.max(
              0.25,
              ...variation.timing.map((item) => item.max_offset_seconds),
            );
            return (
              <article
                className="tg-variation-card"
                key={`${variation.series_id}:${variation.map}:${variation.side}`}
              >
                <header>
                  <span className="tg-match-index">{String(index + 1).padStart(2, '0')}</span>
                  <div>
                    <strong>{variation.series_label}</strong>
                    <small>Series {variation.series_id}</small>
                    <small>
                      {variation.map} <i /> {variation.side}
                    </small>
                  </div>
                  <span className="tg-match-support">{variation.round_support}R</span>
                </header>
                <div className="tg-variation-stats">
                  <span>
                    <strong>{variation.occurrence_count}</strong> occurrences
                  </span>
                  <span>
                    <strong>{variation.median_span_seconds.toFixed(1)}s</strong> median span
                  </span>
                </div>
                <div className="tg-timing-list">
                  {variation.timing.map((timing) => (
                    <div className="tg-timing-row" key={timing.ability}>
                      <span title={timing.ability}>{timing.ability}</span>
                      <div className="tg-timing-track">
                        <i
                          style={{
                            left: `${Math.min(96, (timing.median_offset_seconds / maxOffset) * 100)}%`,
                          }}
                        />
                      </div>
                      <strong>+{timing.median_offset_seconds.toFixed(1)}s</strong>
                    </div>
                  ))}
                </div>
              </article>
            );
          })}
        </div>
      )}
      <p className="tg-variation-note">
        Timing marks show medians relative to each occurrence’s first recorded event; they are not a
        causal or strategic-intent measure.
      </p>
    </section>
  );
}

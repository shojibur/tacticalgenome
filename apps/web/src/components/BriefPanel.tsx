import type { TeamBrief } from '../api/genome';

function percentage(value: number | null): string {
  return value === null ? '—' : `${Math.round(value * 100)}%`;
}

function count(value: number | null): string {
  return value === null ? '—' : value.toFixed(1);
}

export function BriefPanel({
  brief,
  loading,
  onSelectPattern,
}: {
  brief: TeamBrief | null;
  loading: boolean;
  onSelectPattern: (patternId: string) => void;
}) {
  return (
    <section className="tg-brief" aria-label="Intelligence brief">
      <header className="tg-section-heading">
        <div>
          <span className="tg-kicker">04 / INTELLIGENCE BRIEF</span>
          <h2>Signals worth inspecting</h2>
        </div>
        {brief && <span className="tg-brief-sample">{brief.analyzed_rounds} analyzed rounds</span>}
      </header>

      {loading && (
        <p className="tg-brief-empty" aria-live="polite">
          Building the filtered evidence brief…
        </p>
      )}
      {!loading && !brief && (
        <p className="tg-brief-empty">The local brief is unavailable for this view.</p>
      )}
      {brief && (
        <>
          <div className="tg-brief-signal" aria-label="Artifact-wide shuffled null comparison">
            <div className="tg-brief-signal-title">
              <span className="tg-kicker">ARTIFACT-WIDE NULL CHECK</span>
              <strong>{brief.artifact_pattern_count} observed patterns</strong>
            </div>
            <div className="tg-brief-metric">
              <span>NULL MEAN</span>
              <strong>{count(brief.null_baseline.candidate_count_mean)}</strong>
            </div>
            <div className="tg-brief-metric">
              <span>NULL MAX</span>
              <strong>{brief.null_baseline.candidate_count_max ?? '—'}</strong>
            </div>
            <div className="tg-brief-metric">
              <span>EMPIRICAL P</span>
              <strong>{percentage(brief.null_baseline.empirical_p_at_least_observed)}</strong>
            </div>
            <p>{brief.null_scope}</p>
          </div>

          <div className="tg-brief-findings" aria-label="Ranked evidence findings">
            {brief.findings.length === 0 ? (
              <p className="tg-brief-empty">No recurring patterns are available in this filter.</p>
            ) : (
              brief.findings.map((finding, index) => (
                <button
                  className="tg-brief-finding"
                  key={finding.pattern_id}
                  onClick={() => onSelectPattern(finding.pattern_id)}
                  type="button"
                  aria-label={`Open ${finding.label} in genome explorer`}
                >
                  <span className="tg-brief-rank">{String(index + 1).padStart(2, '0')}</span>
                  <span className="tg-brief-finding-main">
                    <strong>{finding.label}</strong>
                    <small>{finding.evidence_summary}</small>
                    <span className="tg-brief-tags">
                      <i>
                        {finding.round_support}/{finding.analyzed_rounds} ROUNDS
                      </i>
                      <i>{finding.series_support} SERIES</i>
                      <i>{finding.distinct_players} PLAYERS</i>
                      {finding.dominant_map && (
                        <i>
                          {finding.dominant_map} {percentage(finding.dominant_map_share)}
                        </i>
                      )}
                      {finding.dominant_side && (
                        <i>
                          {finding.dominant_side} {percentage(finding.dominant_side_share)}
                        </i>
                      )}
                      {finding.small_sample && <i className="warning">SMALL SAMPLE</i>}
                      {finding.outcome_separated && <i className="warning">INTERVALS SEPARATE</i>}
                    </span>
                  </span>
                  <span className="tg-brief-outcome">
                    <strong>{percentage(finding.outcomes.rate)}</strong>
                    <small>
                      {finding.outcomes.wins}/{finding.outcomes.rounds} wins
                    </small>
                    <small>{finding.median_span_seconds.toFixed(1)}s span</small>
                  </span>
                  <span className="tg-brief-open" aria-hidden="true">
                    ↗
                  </span>
                </button>
              ))
            )}
          </div>
          <p className="tg-brief-caveat">
            Findings are descriptive temporal co-occurrences. Outcome differences do not establish
            intent or causal effects; the null baseline is not recalculated for map or side filters.
          </p>
        </>
      )}
    </section>
  );
}

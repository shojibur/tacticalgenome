import type { PatternEvidence, RateEstimate } from '../api/genome';

function percentage(value: number | null): string {
  return value === null ? '—' : `${Math.round(value * 100)}%`;
}

function interval(rate: RateEstimate): string {
  if (rate.interval_low === null || rate.interval_high === null) return 'No outcome sample';
  return `95% interval ${percentage(rate.interval_low)}–${percentage(rate.interval_high)}`;
}

export function InsightCard({ evidence }: { evidence: PatternEvidence | null }) {
  const context = evidence?.context;

  if (!evidence || !context) {
    return (
      <section className="tg-insight tg-insight-empty" aria-label="Evidence-backed insight">
        <span className="tg-kicker">FIELD NOTE / EVIDENCE</span>
        <h2>Insight awaits a selected pattern</h2>
        <p>Choose a recurring sequence to see its round coverage and observed outcomes.</p>
      </section>
    );
  }

  return (
    <section className="tg-insight" aria-label="Evidence-backed insight">
      <header className="tg-section-heading">
        <div>
          <span className="tg-kicker">FIELD NOTE / OBSERVED</span>
          <h2>Evidence snapshot</h2>
        </div>
        <span className="tg-observed-tag">DESCRIPTIVE</span>
      </header>
      <p className="tg-insight-pattern">{evidence.pattern.label}</p>
      <div className="tg-insight-support">
        <strong>
          {context.pattern_rounds}
          <span> / {context.analyzed_rounds}</span>
        </strong>
        <p>eligible rounds contain this sequence</p>
        <div
          className="tg-support-rail"
          aria-label={`${context.pattern_rounds} of ${context.analyzed_rounds} eligible rounds`}
        >
          <span
            style={{
              width: `${context.pattern_share === null ? 0 : Math.max(0, Math.min(100, context.pattern_share * 100))}%`,
            }}
          />
        </div>
      </div>
      <div className="tg-outcome-compare">
        <div>
          <span>WITH PATTERN</span>
          <strong>{percentage(context.pattern_outcomes.rate)}</strong>
          <small>
            {context.pattern_outcomes.wins}/{context.pattern_outcomes.rounds} rounds won
          </small>
          <small>{interval(context.pattern_outcomes)}</small>
        </div>
        <div>
          <span>TEAM BASELINE</span>
          <strong>{percentage(context.team_baseline.rate)}</strong>
          <small>
            {context.team_baseline.wins}/{context.team_baseline.rounds} rounds won
          </small>
          <small>{interval(context.team_baseline)}</small>
        </div>
      </div>
      <p className="tg-caveat">
        Association only, not a causal effect. Outcomes may reflect map, side, economy, opponent
        response, or other factors.
      </p>
    </section>
  );
}

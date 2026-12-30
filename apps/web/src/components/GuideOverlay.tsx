import { useState } from 'react';

const steps = [
  {
    number: '01',
    title: 'Choose a team and context',
    copy: 'Filter by map and side to focus the recurring plays in this scouting view.',
  },
  {
    number: '02',
    title: 'Pick a recurring play',
    copy: 'Select a play card or a rung in the genome to see its player links and support.',
  },
  {
    number: '03',
    title: 'Check the rounds behind it',
    copy: 'Use the replay drawer to inspect supporting rounds and compare observed variations.',
  },
];

function wasDismissed(): boolean {
  try {
    return window.localStorage.getItem('tacticalgenome-guide-seen') === 'true';
  } catch {
    return false;
  }
}

export function GuideOverlay({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [dismissed, setDismissed] = useState(wasDismissed);
  const visible = open || !dismissed;

  if (!visible) return null;

  const close = () => {
    setDismissed(true);
    try {
      window.localStorage.setItem('tacticalgenome-guide-seen', 'true');
    } catch {
      // The guide still works when browser storage is unavailable.
    }
    onClose();
  };

  return (
    <div className="coach-guide-backdrop" role="presentation">
      <section
        aria-labelledby="coach-guide-title"
        aria-modal="true"
        className="coach-guide"
        role="dialog"
      >
        <div className="coach-guide-topline">
          <span>SCOUTING WORKFLOW / QUICK START</span>
          <button aria-label="Close guide" onClick={close} type="button">
            ×
          </button>
        </div>
        <h2 id="coach-guide-title">Find the play. Check the evidence.</h2>
        <div className="coach-guide-steps">
          {steps.map((step) => (
            <article key={step.number}>
              <span>{step.number}</span>
              <div>
                <h3>{step.title}</h3>
                <p>{step.copy}</p>
              </div>
            </article>
          ))}
        </div>
        <button className="coach-guide-continue" onClick={close} type="button">
          Start scouting <span aria-hidden="true">→</span>
        </button>
      </section>
    </div>
  );
}

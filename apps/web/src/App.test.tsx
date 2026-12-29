import { cleanup, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import App from './App';

vi.mock('./components/TacticalScene', () => ({
  TacticalScene: () => <div data-testid="scene-placeholder">scene placeholder</div>,
}));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('foundation screen', () => {
  it('shows the S00 disclosure and reports a healthy local API', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({ status: 'ok' }),
      }),
    );

    render(<App />);

    expect(screen.getByRole('heading', { name: /decode the dna/i })).toBeInTheDocument();
    expect(screen.getByText(/not match data or a tactical discovery/i)).toBeInTheDocument();
    expect(screen.getByTestId('scene-placeholder')).toBeInTheDocument();
    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('API online'));
  });

  it('shows API unavailability rather than a fabricated healthy state', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('connection refused')));

    render(<App />);

    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('API unavailable'));
  });
});

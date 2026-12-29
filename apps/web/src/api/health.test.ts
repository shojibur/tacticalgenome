import { afterEach, describe, expect, it, vi } from 'vitest';
import { checkApiHealth } from './health';

afterEach(() => vi.unstubAllGlobals());

describe('checkApiHealth', () => {
  it('accepts a successful, correctly shaped health response', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({ status: 'ok' }),
      }),
    );

    await expect(checkApiHealth()).resolves.toBe('available');
    expect(fetch).toHaveBeenCalledWith('/api/health', {
      headers: { Accept: 'application/json' },
    });
  });

  it('reports an unsuccessful HTTP response as unavailable', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: false }));

    await expect(checkApiHealth()).resolves.toBe('unavailable');
  });

  it('rejects malformed health payloads rather than treating them as healthy', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({ status: 'degraded' }),
      }),
    );

    await expect(checkApiHealth()).resolves.toBe('unavailable');
  });

  it('reports network and JSON parsing failures as unavailable', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('offline')));
    await expect(checkApiHealth()).resolves.toBe('unavailable');

    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => {
          throw new Error('invalid JSON');
        },
      }),
    );
    await expect(checkApiHealth()).resolves.toBe('unavailable');
  });
});

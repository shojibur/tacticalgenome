export type HealthState = 'checking' | 'available' | 'unavailable';

export async function checkApiHealth(): Promise<HealthState> {
  try {
    const response = await fetch('/api/health', {
      headers: { Accept: 'application/json' },
    });
    if (!response.ok) return 'unavailable';

    const payload: unknown = await response.json();
    if (typeof payload !== 'object' || payload === null || !('status' in payload)) {
      return 'unavailable';
    }

    return payload.status === 'ok' ? 'available' : 'unavailable';
  } catch {
    return 'unavailable';
  }
}

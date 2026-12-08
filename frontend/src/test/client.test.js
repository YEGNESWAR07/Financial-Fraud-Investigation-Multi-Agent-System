import { beforeEach, describe, expect, it, vi } from 'vitest';

const { requestMock } = vi.hoisted(() => ({ requestMock: vi.fn() }));

vi.mock('axios', async () => {
  const actual = await vi.importActual('axios');
  const axios = actual.default;
  return {
    ...actual,
    default: {
      ...axios,
      create: () => ({ request: requestMock }),
      isAxiosError: (error) => Boolean(error && error.isAxiosError),
      isCancel: (error) => Boolean(error && error.isCancel),
    },
  };
});

import { API_BASE_URL, getDashboardStats } from '../api/client.js';

describe('API client error normalization', () => {
  beforeEach(() => {
    requestMock.mockReset();
  });

  it('uses a safe backend detail for HTTP errors', async () => {
    requestMock.mockRejectedValueOnce({
      isAxiosError: true,
      response: { status: 422, data: { detail: 'Case identifier is invalid' } },
    });

    await expect(getDashboardStats()).rejects.toThrow('Case identifier is invalid');
  });

  it('distinguishes timeout, cancellation and network failures', async () => {
    requestMock.mockRejectedValueOnce({ isAxiosError: true, code: 'ECONNABORTED' });
    await expect(getDashboardStats()).rejects.toThrow(/did not respond in time/i);

    requestMock.mockRejectedValueOnce({ isAxiosError: true, code: 'ERR_CANCELED' });
    await expect(getDashboardStats()).rejects.toThrow(/cancelled/i);

    requestMock.mockRejectedValueOnce({ isAxiosError: true, code: 'ERR_NETWORK' });
    await expect(getDashboardStats()).rejects.toThrow(new RegExp(API_BASE_URL.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')));
  });

  it('never advertises a hardcoded localhost port in the network message', async () => {
    requestMock.mockRejectedValueOnce({ isAxiosError: true, code: 'ERR_NETWORK' });

    try {
      await getDashboardStats();
      throw new Error('Expected getDashboardStats to reject');
    } catch (error) {
      expect(error.message).toContain(API_BASE_URL);
      expect(error.message).not.toContain('--port 8000');
    }
  });
});

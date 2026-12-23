import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { AboutScreen } from '../screens/AboutScreen';
import { ApiError } from '../lib/api';
import { createMockApi } from './mockApi';

function renderAbout(overrides: Parameters<typeof createMockApi>[0] = {}) {
  const api = createMockApi(overrides);
  const showStatus = vi.fn();
  const onBack = vi.fn();
  render(<AboutScreen api={api} onBack={onBack} showStatus={showStatus} />);
  return { api, showStatus, onBack };
}

describe('AboutScreen', () => {
  it('shows product details and returns on Back', async () => {
    const { onBack } = renderAbout();
    expect(screen.getByRole('heading', { name: 'About VaultPass' })).toBeInTheDocument();
    expect(screen.getByText(/Local encrypted password storage/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Back' }));
    expect(onBack).toHaveBeenCalledTimes(1);
  });

  it('reports when the application is up to date', async () => {
    const { showStatus } = renderAbout();
    await userEvent.click(screen.getByRole('button', { name: 'Check for updates' }));
    expect(await screen.findByText('You are on the latest version (0.1.1).')).toBeInTheDocument();
    expect(showStatus).toHaveBeenCalledWith('success', 'VaultPass is up to date');
  });

  it('checks for an update and installs it', async () => {
    const { api, showStatus } = renderAbout({
      checkForUpdate: vi.fn().mockResolvedValue({
        available: true,
        currentVersion: '0.1.1',
        version: '0.2.0',
        notes: 'Synthetic release notes',
      }),
    });
    await userEvent.click(screen.getByRole('button', { name: 'Check for updates' }));
    expect(await screen.findByText(/Version 0.2.0 is available/)).toBeInTheDocument();
    expect(screen.getByText(/Synthetic release notes/)).toBeInTheDocument();
    expect(showStatus).toHaveBeenCalledWith('info', 'Version 0.2.0 is available');

    await userEvent.click(screen.getByRole('button', { name: 'Install 0.2.0' }));
    await waitFor(() => expect(api.installUpdate).toHaveBeenCalledTimes(1));
    expect(showStatus).toHaveBeenCalledWith(
      'info',
      'Update installed. Restarting VaultPass...',
    );
  });

  it('reports update check and install failures', async () => {
    const { showStatus } = renderAbout({
      checkForUpdate: vi
        .fn()
        .mockRejectedValueOnce(
          new ApiError('UPDATE_CHECK_FAILED', 'Could not check for updates. Try again later.'),
        )
        .mockResolvedValue({
          available: true,
          currentVersion: '0.1.1',
          version: '0.2.0',
          notes: null,
        }),
      installUpdate: vi
        .fn()
        .mockRejectedValue(new ApiError('UPDATE_FAILED', 'Could not install the update')),
    });
    await userEvent.click(screen.getByRole('button', { name: 'Check for updates' }));
    await waitFor(() =>
      expect(showStatus).toHaveBeenCalledWith(
        'error',
        'Could not check for updates. Try again later.',
      ),
    );
    await userEvent.click(screen.getByRole('button', { name: 'Check for updates' }));
    await userEvent.click(await screen.findByRole('button', { name: 'Install 0.2.0' }));
    await waitFor(() =>
      expect(showStatus).toHaveBeenCalledWith('error', 'Could not install the update'),
    );
  });
});

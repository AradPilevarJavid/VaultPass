import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { GenerateScreen } from '../screens/GenerateScreen';
import { ApiError } from '../lib/api';
import { createMockApi } from './mockApi';

function renderGenerate(overrides: Parameters<typeof createMockApi>[0] = {}) {
  const api = createMockApi(overrides);
  const showStatus = vi.fn();
  const onBack = vi.fn();
  const onSaveToVault = vi.fn();
  render(
    <GenerateScreen
      api={api}
      onBack={onBack}
      onSaveToVault={onSaveToVault}
      showStatus={showStatus}
    />,
  );
  return { api, showStatus, onBack, onSaveToVault };
}

describe('GenerateScreen', () => {
  it('generates a password with the selected length and character sets', async () => {
    const { api } = renderGenerate();
    await userEvent.click(screen.getByRole('button', { name: 'Generate' }));
    expect(await screen.findByText('aaaaaaaaaaaaaaaa')).toBeInTheDocument();
    expect(api.generatePassword).toHaveBeenCalledWith(16, {
      upper: true,
      lower: true,
      digits: true,
      punctuation: true,
    });
    expect(screen.getByText('Strong')).toBeInTheDocument();
    expect(screen.getByRole('progressbar', { name: 'Password strength' })).toHaveAttribute(
      'aria-valuenow',
      '100',
    );
  });

  it('updates toggles and length before generating', async () => {
    const { api } = renderGenerate();
    await userEvent.click(screen.getByRole('button', { name: 'Uppercase A to Z' }));
    expect(screen.getByRole('button', { name: 'Uppercase A to Z' })).toHaveAttribute(
      'aria-pressed',
      'false',
    );
    const slider = screen.getByLabelText('Length');
    fireEvent.change(slider, { target: { value: '24' } });
    await userEvent.click(screen.getByRole('button', { name: 'Generate' }));
    await waitFor(() =>
      expect(api.generatePassword).toHaveBeenCalledWith(24, {
        upper: false,
        lower: true,
        digits: true,
        punctuation: true,
      }),
    );
  });

  it('copies the generated password', async () => {
    const { api, showStatus } = renderGenerate();
    expect(screen.getByRole('button', { name: 'Copy' })).toBeDisabled();
    await userEvent.click(screen.getByRole('button', { name: 'Generate' }));
    await screen.findByText('aaaaaaaaaaaaaaaa');
    await userEvent.click(screen.getByRole('button', { name: 'Copy' }));
    expect(api.copyGeneratedPassword).toHaveBeenCalledWith('aaaaaaaaaaaaaaaa');
    expect(showStatus).toHaveBeenCalledWith('success', 'Copied to clipboard');
  });

  it('passes the generated password to the add screen', async () => {
    const { onSaveToVault } = renderGenerate();
    expect(screen.getByRole('button', { name: 'Save to Vault' })).toBeDisabled();
    await userEvent.click(screen.getByRole('button', { name: 'Generate' }));
    await screen.findByText('aaaaaaaaaaaaaaaa');
    await userEvent.click(screen.getByRole('button', { name: 'Save to Vault' }));
    expect(onSaveToVault).toHaveBeenCalledWith('aaaaaaaaaaaaaaaa');
  });

  it('reports generation and clipboard errors', async () => {
    const { showStatus } = renderGenerate({
      generatePassword: vi
        .fn()
        .mockRejectedValueOnce(new ApiError('VALIDATION', 'Password length must be between 4 and 128'))
        .mockResolvedValue({ password: 'synthetic-password', strength: 80 }),
      copyGeneratedPassword: vi
        .fn()
        .mockRejectedValue(new ApiError('CLIPBOARD_UNAVAILABLE', 'Clipboard unavailable')),
    });
    await userEvent.click(screen.getByRole('button', { name: 'Generate' }));
    await waitFor(() =>
      expect(showStatus).toHaveBeenCalledWith(
        'error',
        'Password length must be between 4 and 128',
      ),
    );
    await userEvent.click(screen.getByRole('button', { name: 'Generate' }));
    await screen.findByText('synthetic-password');
    await userEvent.click(screen.getByRole('button', { name: 'Copy' }));
    await waitFor(() =>
      expect(showStatus).toHaveBeenCalledWith('error', 'Clipboard unavailable'),
    );
  });

  it('calls back when Back is pressed', async () => {
    const { onBack } = renderGenerate();
    await userEvent.click(screen.getByRole('button', { name: 'Back' }));
    expect(onBack).toHaveBeenCalledTimes(1);
  });
});

import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import App from '../App';
import { ApiError } from '../lib/api';
import { createMockApi } from './mockApi';

async function loginUser(api = createMockApi()) {
  render(<App api={api} />);
  const input = await screen.findByLabelText('Master password');
  await userEvent.type(input, 'synthetic-master');
  await userEvent.click(screen.getByRole('button', { name: 'Unlock' }));
  await screen.findByRole('heading', { name: 'Vault' });
  return api;
}

describe('App', () => {
  it('shows the unlock screen after checking the vault', async () => {
    const api = createMockApi();
    render(<App api={api} />);
    expect(screen.getByText('Opening VaultPass')).toBeInTheDocument();
    expect(await screen.findByRole('heading', { name: 'Unlock your vault' })).toBeInTheDocument();
    expect(api.status).toHaveBeenCalledTimes(1);
  });

  it('offers vault creation when no vault exists', async () => {
    const api = createMockApi({
      status: vi.fn().mockResolvedValue({ vaultExists: false, unlocked: false }),
    });
    render(<App api={api} />);
    expect(await screen.findByText('No vault found on this machine.')).toBeInTheDocument();
  });

  it('shows a status error when the vault cannot be inspected', async () => {
    const api = createMockApi({
      status: vi.fn().mockRejectedValue(new ApiError('VAULT_UNREADABLE', 'Vault files are unreadable')),
    });
    render(<App api={api} />);
    expect(await screen.findByRole('alert')).toHaveTextContent('Vault files are unreadable');
  });

  it('rejects a wrong master password and stays on the auth screen', async () => {
    const api = createMockApi({
      unlockVault: vi.fn().mockResolvedValue(false),
    });
    render(<App api={api} />);
    await userEvent.type(await screen.findByLabelText('Master password'), 'wrong');
    await userEvent.click(screen.getByRole('button', { name: 'Unlock' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Wrong master password');
    expect(screen.getByRole('heading', { name: 'Unlock your vault' })).toBeInTheDocument();
  });

  it('logs in, navigates between screens, and moves back with Escape', async () => {
    const api = await loginUser();
    expect(api.unlockVault).toHaveBeenCalledWith('synthetic-master');
    expect(screen.getByRole('status')).toHaveTextContent('Login successful');

    await userEvent.click(screen.getByRole('button', { name: 'Manage passwords' }));
    expect(screen.getByRole('heading', { name: 'Manage Saved Passwords' })).toBeInTheDocument();

    await userEvent.keyboard('{Escape}');
    expect(screen.getByRole('heading', { name: 'Vault' })).toBeInTheDocument();

    await userEvent.click(screen.getByRole('button', { name: 'Add password' }));
    expect(screen.getByRole('heading', { name: 'Add New Password' })).toBeInTheDocument();
    await userEvent.keyboard('{Escape}');
    expect(screen.getByRole('heading', { name: 'Vault' })).toBeInTheDocument();
  });

  it('supports keyboard shortcuts on the main menu', async () => {
    const api = await loginUser();
    await userEvent.keyboard('{Alt>}g{/Alt}');
    expect(screen.getByRole('heading', { name: 'Generate Password' })).toBeInTheDocument();
    await userEvent.keyboard('{Escape}');
    await userEvent.keyboard('{Alt>}i{/Alt}');
    expect(screen.getByRole('heading', { name: 'Import Browser Passwords' })).toBeInTheDocument();
    await userEvent.keyboard('{Escape}');
    await userEvent.keyboard('{Alt>}a{/Alt}');
    expect(screen.getByRole('heading', { name: 'About VaultPass' })).toBeInTheDocument();
    await userEvent.keyboard('{Escape}');
    await userEvent.keyboard('{Alt>}q{/Alt}');
    expect(api.quitApp).toHaveBeenCalledTimes(1);
  });

  it('locks the vault and returns to the auth screen', async () => {
    const api = await loginUser();
    await userEvent.click(screen.getByRole('button', { name: 'Lock vault' }));
    await waitFor(() => expect(api.lockVault).toHaveBeenCalledTimes(1));
    expect(await screen.findByRole('heading', { name: 'Unlock your vault' })).toBeInTheDocument();
  });

  it('shows an error when quitting fails', async () => {
    const api = createMockApi({
      quitApp: vi.fn().mockRejectedValue(new ApiError('ERROR', 'Could not close VaultPass')),
    });
    await loginUser(api);
    await userEvent.click(screen.getByRole('button', { name: 'Quit VaultPass' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not close VaultPass');
  });

  it('opens imported management from the import screen', async () => {
    await loginUser();
    await userEvent.click(screen.getByRole('button', { name: 'Import browser' }));
    const main = screen.getByRole('main');
    await userEvent.click(within(main).getByRole('button', { name: 'Manage Imported' }));
    expect(
      screen.getByRole('heading', { name: 'Manage Imported Passwords' }),
    ).toBeInTheDocument();
    await userEvent.keyboard('{Escape}');
    expect(screen.getByRole('heading', { name: 'Import Browser Passwords' })).toBeInTheDocument();
  });
});

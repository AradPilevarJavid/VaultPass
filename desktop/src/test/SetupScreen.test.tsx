import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { AuthScreen } from '../screens/AuthScreen';
import { ApiError } from '../lib/api';
import { createMockApi } from './mockApi';

describe('AuthScreen', () => {
  it('starts in login mode and switches to vault setup when requested', async () => {
    const api = createMockApi();
    render(
      <AuthScreen
        api={api}
        initialVaultExists={false}
        onAuthenticated={vi.fn()}
      />,
    );
    expect(screen.queryByText('No vault found on this machine.')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Create Vault' }));
    expect(screen.getByRole('heading', { name: 'Create a master password' })).toBeInTheDocument();
  });

  it('requires a master password before unlocking', async () => {
    const api = createMockApi();
    render(<AuthScreen api={api} initialVaultExists={true} onAuthenticated={vi.fn()} />);
    await userEvent.click(screen.getByRole('button', { name: 'Unlock' }));
    expect(screen.getByRole('alert')).toHaveTextContent('Enter your master password');
    expect(api.unlockVault).not.toHaveBeenCalled();
  });

  it('shows setup mode when the backend reports no vault', async () => {
    const api = createMockApi({
      unlockVault: vi.fn().mockRejectedValue(new ApiError('NO_VAULT', 'No vault found. Create one.')),
    });
    render(<AuthScreen api={api} initialVaultExists={true} onAuthenticated={vi.fn()} />);
    await userEvent.type(screen.getByLabelText('Master password'), 'synthetic-master');
    await userEvent.click(screen.getByRole('button', { name: 'Unlock' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('No vault found. Create one.');
    expect(screen.getByRole('button', { name: 'Create Vault' })).toBeInTheDocument();
  });

  it('validates setup length and confirmation', async () => {
    const api = createMockApi();
    render(<AuthScreen api={api} initialVaultExists={false} onAuthenticated={vi.fn()} />);
    await userEvent.click(screen.getByRole('button', { name: 'Create Vault' }));

    const master = screen.getByLabelText('Master password');
    const confirm = screen.getByLabelText('Confirm password');

    await userEvent.type(master, 'abc');
    await userEvent.type(confirm, 'abc');
    await userEvent.click(screen.getByRole('button', { name: 'Create Vault' }));
    expect(screen.getByRole('alert')).toHaveTextContent(
      'Master password must be at least 4 characters',
    );

    await userEvent.type(master, 'd');
    await userEvent.type(confirm, 'x');
    await userEvent.click(screen.getByRole('button', { name: 'Create Vault' }));
    expect(screen.getByRole('alert')).toHaveTextContent('Passwords do not match');
    expect(api.createVault).not.toHaveBeenCalled();
  });

  it('creates the vault and reports success', async () => {
    const api = createMockApi();
    const onAuthenticated = vi.fn();
    render(
      <AuthScreen api={api} initialVaultExists={false} onAuthenticated={onAuthenticated} />,
    );
    await userEvent.click(screen.getByRole('button', { name: 'Create Vault' }));
    await userEvent.type(screen.getByLabelText('Master password'), 'synthetic-master');
    await userEvent.type(screen.getByLabelText('Confirm password'), 'synthetic-master');
    await userEvent.click(screen.getByRole('button', { name: 'Create Vault' }));
    await waitFor(() =>
      expect(onAuthenticated).toHaveBeenCalledWith('Vault created successfully'),
    );
    expect(api.createVault).toHaveBeenCalledWith('synthetic-master');
  });

  it('reports a refusal when creation fails', async () => {
    const api = createMockApi({
      createVault: vi.fn().mockRejectedValue(
        new ApiError('ALREADY_EXISTS', 'Vault files already exist or are unreadable; refusing to overwrite'),
      ),
    });
    render(
      <AuthScreen api={api} initialVaultExists={false} onAuthenticated={vi.fn()} />,
    );
    await userEvent.click(screen.getByRole('button', { name: 'Create Vault' }));
    await userEvent.type(screen.getByLabelText('Master password'), 'synthetic-master');
    await userEvent.type(screen.getByLabelText('Confirm password'), 'synthetic-master');
    await userEvent.click(screen.getByRole('button', { name: 'Create Vault' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('refusing to overwrite');
  });

  it('toggles password visibility', async () => {
    render(
      <AuthScreen api={createMockApi()} initialVaultExists={true} onAuthenticated={vi.fn()} />,
    );
    const master = screen.getByLabelText('Master password');
    expect(master).toHaveAttribute('type', 'password');
    await userEvent.click(screen.getByRole('button', { name: 'Show master password' }));
    expect(master).toHaveAttribute('type', 'text');
    expect(
      screen.getByRole('button', { name: 'Hide master password' }),
    ).toHaveAttribute('aria-pressed', 'true');
  });
});

import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { ManageScreen } from '../screens/ManageScreen';
import { ApiError } from '../lib/api';
import type { CredentialDetail, CredentialSummary } from '../lib/types';
import { createMockApi } from './mockApi';

const SUMMARIES: CredentialSummary[] = [
  { key: 'Alpha', service: 'Alpha', username: 'ada' },
  { key: 'Beta', service: 'Beta', username: 'grace' },
];

const DETAILS: Record<string, CredentialDetail> = {
  Alpha: { key: 'Alpha', service: 'Alpha', username: 'ada', password: 'secret-alpha' },
  Beta: { key: 'Beta', service: 'Beta', username: 'grace', password: 'secret-beta' },
};

function renderManage(
  overrides: Parameters<typeof createMockApi>[0] = {},
  scope: 'manual' | 'imported' = 'manual',
) {
  const api = createMockApi({
    listCredentials: vi.fn().mockResolvedValue(SUMMARIES),
    getCredential: vi
      .fn()
      .mockImplementation((_scope: string, key: string) => Promise.resolve(DETAILS[key])),
    ...overrides,
  });
  const showStatus = vi.fn();
  const onBack = vi.fn();
  render(
    <ManageScreen api={api} scope={scope} onBack={onBack} showStatus={showStatus} />,
  );
  return { api, showStatus, onBack };
}

describe('ManageScreen', () => {
  it('lists metadata and loads the password only for the selected account', async () => {
    const { api } = renderManage();
    expect(await screen.findByText('Alpha')).toBeInTheDocument();
    expect(screen.queryByDisplayValue('secret-alpha')).not.toBeInTheDocument();
    expect(api.getCredential).not.toHaveBeenCalled();

    await userEvent.click(screen.getByRole('button', { name: 'Alpha Username: ada' }));
    await waitFor(() => expect(api.getCredential).toHaveBeenCalledWith('manual', 'Alpha'));
    expect(await screen.findByDisplayValue('secret-alpha')).toBeInTheDocument();
    expect(screen.getByLabelText('Password')).toHaveAttribute('type', 'password');

    await userEvent.click(screen.getByRole('button', { name: 'Show password' }));
    expect(screen.getByLabelText('Password')).toHaveAttribute('type', 'text');
  });

  it('filters accounts by service or username and clears the selection', async () => {
    renderManage();
    await screen.findByText('Alpha');
    await userEvent.type(screen.getByLabelText('Search accounts'), 'grace');
    expect(screen.queryByText('Alpha')).not.toBeInTheDocument();
    expect(screen.getByText('Beta')).toBeInTheDocument();
    expect(screen.getByText('1 of 2 accounts')).toBeInTheDocument();

    await userEvent.clear(screen.getByLabelText('Search accounts'));
    await userEvent.type(screen.getByLabelText('Search accounts'), 'missing');
    expect(screen.getByText('No accounts match "missing".')).toBeInTheDocument();
  });

  it('saves a new account and refreshes the list', async () => {
    const { api, showStatus } = renderManage();
    await screen.findByText('Alpha');
    await userEvent.type(screen.getByLabelText('Service name'), 'Gamma');
    await userEvent.type(screen.getByLabelText('Username'), 'linus');
    await userEvent.type(screen.getByLabelText('Password'), 'secret-gamma');
    await userEvent.click(screen.getByRole('button', { name: 'Save' }));
    await waitFor(() =>
      expect(api.saveNewCredential).toHaveBeenCalledWith(
        'manual',
        'Gamma',
        'linus',
        'secret-gamma',
      ),
    );
    expect(showStatus).toHaveBeenCalledWith('success', "Saved 'Gamma'");
  });

  it('requires a service and password before saving', async () => {
    const { api, showStatus } = renderManage();
    await screen.findByText('Alpha');
    await userEvent.click(screen.getByRole('button', { name: 'Save' }));
    expect(showStatus).toHaveBeenCalledWith('error', 'Service and password are required');
    expect(api.saveNewCredential).not.toHaveBeenCalled();
  });

  it('reports duplicate updates', async () => {
    const { api, showStatus } = renderManage({
      updateCredential: vi.fn().mockResolvedValue(null),
    });
    await screen.findByText('Alpha');
    await userEvent.click(screen.getByRole('button', { name: 'Alpha Username: ada' }));
    await screen.findByDisplayValue('secret-alpha');
    await userEvent.click(screen.getByRole('button', { name: 'Save' }));
    await waitFor(() =>
      expect(showStatus).toHaveBeenCalledWith(
        'error',
        'That service and username already exist',
      ),
    );
    expect(api.updateCredential).toHaveBeenCalled();
  });

  it('copies the selected password and updates the status', async () => {
    const { api, showStatus } = renderManage();
    await screen.findByText('Alpha');
    await userEvent.click(screen.getByRole('button', { name: 'Alpha Username: ada' }));
    await userEvent.click(screen.getByRole('button', { name: 'Copy Pass' }));
    expect(api.copyCredentialPassword).toHaveBeenCalledWith('manual', 'Alpha');
    expect(showStatus).toHaveBeenCalledWith(
      'success',
      'Copied password for Alpha service and ada username',
    );
  });

  it('reports clipboard failures', async () => {
    const { showStatus } = renderManage({
      copyCredentialPassword: vi
        .fn()
        .mockRejectedValue(new ApiError('CLIPBOARD_UNAVAILABLE', 'Clipboard unavailable')),
    });
    await screen.findByText('Alpha');
    await userEvent.click(screen.getByRole('button', { name: 'Alpha Username: ada' }));
    await userEvent.click(screen.getByRole('button', { name: 'Copy Pass' }));
    await waitFor(() =>
      expect(showStatus).toHaveBeenCalledWith('error', 'Clipboard unavailable'),
    );
  });

  it('deletes the selected account and reloads', async () => {
    const { api, showStatus } = renderManage();
    await screen.findByText('Alpha');
    await userEvent.click(screen.getByRole('button', { name: 'Alpha Username: ada' }));
    await userEvent.click(screen.getByRole('button', { name: 'Delete' }));
    await waitFor(() => expect(api.deleteCredential).toHaveBeenCalledWith('manual', 'Alpha'));
    expect(showStatus).toHaveBeenCalledWith('success', "Deleted 'Alpha'");
    await waitFor(() => expect(api.listCredentials).toHaveBeenCalledTimes(2));
  });

  it('reorders without search active and blocks reordering during search', async () => {
    const { api, showStatus } = renderManage();
    await screen.findByText('Beta');
    const rows = screen.getAllByRole('listitem');
    await userEvent.click(within(rows[1]).getByRole('button', { name: 'Move Beta up' }));
    expect(api.reorderCredentials).toHaveBeenCalledWith('manual', ['Beta', 'Alpha']);
    expect(showStatus).toHaveBeenCalledWith('success', 'Password order saved');

    await userEvent.type(screen.getByLabelText('Search accounts'), 'a');
    expect(screen.getByRole('button', { name: 'Move Beta up' })).toBeDisabled();
  });

  it('reports open-website validation failures', async () => {
    const { showStatus } = renderManage({
      openCredentialService: vi
        .fn()
        .mockRejectedValue(new ApiError('INVALID_URL', 'bad address')),
    });
    await screen.findByText('Alpha');
    const rows = screen.getAllByRole('listitem');
    await userEvent.click(within(rows[0]).getByRole('button', { name: 'Open website for Alpha' }));
    await waitFor(() =>
      expect(showStatus).toHaveBeenCalledWith('warning', 'bad address'),
    );
  });

  it('disables all changes when the vault cannot be read', async () => {
    const { api } = renderManage({
      listCredentials: vi.fn().mockRejectedValue(
        new ApiError('VAULT_UNREADABLE', 'Vault data is unreadable; changes are disabled'),
      ),
    });
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Vault data is unreadable; changes are disabled',
    );
    expect(screen.getByLabelText('Search accounts')).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Save' })).toBeDisabled();
    expect(api.saveNewCredential).not.toHaveBeenCalled();
  });

  it('keeps imported accounts locked until one is selected', async () => {
    const { api, showStatus } = renderManage(
      {
        saveNewCredential: vi.fn(),
      },
      'imported',
    );
    await screen.findByText('Alpha');
    expect(screen.queryByRole('button', { name: 'Save New' })).not.toBeInTheDocument();
    expect(screen.getByLabelText('Service name')).toBeDisabled();
    await userEvent.click(screen.getByRole('button', { name: 'Beta Username: grace' }));
    await waitFor(() => expect(screen.getByLabelText('Service name')).toBeEnabled());

    await userEvent.click(screen.getByRole('button', { name: 'Copy Pass' }));
    expect(api.copyCredentialPassword).toHaveBeenCalledWith('imported', 'Beta');
    expect(showStatus).toHaveBeenCalledWith('success', 'Copied password to clipboard');
  });
});

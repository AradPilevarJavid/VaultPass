import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { AddScreen } from '../screens/AddScreen';
import { ApiError } from '../lib/api';
import { createMockApi } from './mockApi';

describe('AddScreen', () => {
  it('requires a service and a password', async () => {
    const api = createMockApi();
    const showStatus = vi.fn();
    render(<AddScreen api={api} onBack={vi.fn()} showStatus={showStatus} />);
    await userEvent.click(screen.getByRole('button', { name: 'Save' }));
    expect(showStatus).toHaveBeenCalledWith('error', 'Service and password are required');
    expect(api.saveCredential).not.toHaveBeenCalled();
  });

  it('saves a trimmed credential and resets the form', async () => {
    const api = createMockApi();
    const showStatus = vi.fn();
    render(<AddScreen api={api} onBack={vi.fn()} showStatus={showStatus} />);

    await userEvent.type(screen.getByLabelText('Service name'), '  example.test  ');
    await userEvent.type(screen.getByLabelText('Username'), ' ada ');
    await userEvent.type(screen.getByLabelText('Password'), 'synthetic-secret');
    await userEvent.click(screen.getByRole('button', { name: 'Save' }));

    await waitFor(() =>
      expect(showStatus).toHaveBeenCalledWith('success', "Saved 'example.test'"),
    );
    expect(api.saveCredential).toHaveBeenCalledWith(
      'manual',
      'example.test',
      'ada',
      'synthetic-secret',
    );
    expect(screen.getByLabelText('Service name')).toHaveValue('');
    expect(screen.getByLabelText('Password')).toHaveValue('');
  });

  it('reports save errors without clearing the form', async () => {
    const api = createMockApi({
      saveCredential: vi.fn().mockRejectedValue(
        new ApiError('VAULT_UNREADABLE', 'Vault data is unreadable; nothing was saved'),
      ),
    });
    const showStatus = vi.fn();
    render(<AddScreen api={api} onBack={vi.fn()} showStatus={showStatus} />);
    await userEvent.type(screen.getByLabelText('Service name'), 'example.test');
    await userEvent.type(screen.getByLabelText('Password'), 'synthetic-secret');
    await userEvent.click(screen.getByRole('button', { name: 'Save' }));
    await waitFor(() =>
      expect(showStatus).toHaveBeenCalledWith(
        'error',
        'Vault data is unreadable; nothing was saved',
      ),
    );
    expect(screen.getByLabelText('Service name')).toHaveValue('example.test');
  });

  it('keeps a generated password masked with a hint', async () => {
    render(
      <AddScreen
        api={createMockApi()}
        initialPassword="synthetic-generated"
        onBack={vi.fn()}
        showStatus={vi.fn()}
      />,
    );
    expect(screen.getByLabelText('Password')).toHaveValue('synthetic-generated');
    expect(screen.getByLabelText('Password')).toHaveAttribute('type', 'password');
    expect(screen.getByText(/Filled from the generator/)).toBeInTheDocument();
  });

  it('goes back when requested', async () => {
    const onBack = vi.fn();
    render(<AddScreen api={createMockApi()} onBack={onBack} showStatus={vi.fn()} />);
    await userEvent.click(screen.getByRole('button', { name: 'Back' }));
    expect(onBack).toHaveBeenCalledTimes(1);
  });
});

import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { AddScreen } from '../screens/AddScreen';
import { AuthScreen } from '../screens/AuthScreen';
import { ManageScreen } from '../screens/ManageScreen';
import { createMockApi } from './mockApi';

describe('RTL and keyboard accessibility', () => {
  it('lets the browser shape bidirectional text in credential inputs', () => {
    render(<AddScreen api={createMockApi()} onBack={vi.fn()} showStatus={vi.fn()} />);
    for (const label of ['Service name', 'Username', 'Password']) {
      expect(screen.getByLabelText(label)).toHaveAttribute('dir', 'auto');
    }
  });

  it('marks master password inputs and status messages as bidirectional', async () => {
    const api = createMockApi({
      unlockVault: vi.fn().mockResolvedValue(false),
    });
    render(
      <AuthScreen
        api={api}
        initialVaultExists={true}
        onAuthenticated={vi.fn()}
      />,
    );
    expect(screen.getByLabelText('Master password')).toHaveAttribute('dir', 'auto');
    await userEvent.type(screen.getByLabelText('Master password'), 'wrong');
    await userEvent.click(screen.getByRole('button', { name: 'Unlock' }));
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveAttribute('aria-live', 'assertive');
    expect(alert.querySelector('[dir="auto"]')).not.toBeNull();
  });

  it('keeps search and editor fields bidirectional', async () => {
    render(
      <ManageScreen
        api={createMockApi({
          listCredentials: vi.fn().mockResolvedValue([]),
        })}
        scope="manual"
        onBack={vi.fn()}
        showStatus={vi.fn()}
      />,
    );
    expect(await screen.findByLabelText('Search accounts')).toHaveAttribute('dir', 'auto');
    for (const label of ['Service name', 'Username', 'Password']) {
      expect(screen.getByLabelText(label)).toHaveAttribute('dir', 'auto');
    }
  });

  it('shows an explicit message when the list is empty', async () => {
    render(
      <ManageScreen
        api={createMockApi({ listCredentials: vi.fn().mockResolvedValue([]) })}
        scope="imported"
        onBack={vi.fn()}
        showStatus={vi.fn()}
      />,
    );
    expect(
      await screen.findByText(/No imported accounts yet/),
    ).toBeInTheDocument();
  });
});

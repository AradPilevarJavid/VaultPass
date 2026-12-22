import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { AboutScreen } from '../screens/AboutScreen';

describe('AboutScreen', () => {
  it('shows product details and returns on Back', async () => {
    const onBack = vi.fn();
    render(<AboutScreen onBack={onBack} />);
    expect(screen.getByRole('heading', { name: 'About VaultPass' })).toBeInTheDocument();
    expect(screen.getByText(/Local encrypted password storage/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Back' }));
    expect(onBack).toHaveBeenCalledTimes(1);
  });
});

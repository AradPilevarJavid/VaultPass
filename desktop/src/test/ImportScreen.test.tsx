import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { ImportScreen } from '../screens/ImportScreen';
import { importResultNotice } from '../lib/importNotice';
import { ApiError } from '../lib/api';
import type { ImportResult } from '../lib/types';
import { createMockApi } from './mockApi';

const RESULT: ImportResult = {
  imported: 0,
  duplicates: 0,
  invalid: 0,
  errors: [],
  entries: [],
};

describe('importResultNotice', () => {
  it('formats imported, duplicate, invalid, and empty results', () => {
    expect(importResultNotice({ ...RESULT, imported: 1 }, 'chrome')).toEqual({
      tone: 'success',
      message: 'Imported 1 Chrome password',
    });
    expect(
      importResultNotice({ ...RESULT, imported: 3, duplicates: 2, invalid: 1 }, 'firefox'),
    ).toEqual({
      tone: 'success',
      message: 'Imported 3 Firefox passwords (2 duplicates skipped, 1 invalid)',
    });
    expect(importResultNotice({ ...RESULT, duplicates: 2 }, 'chrome')).toEqual({
      tone: 'warning',
      message: 'All 2 entries were already in the vault',
    });
    expect(importResultNotice(RESULT, 'firefox')).toEqual({
      tone: 'warning',
      message: 'No valid passwords found in that CSV file',
    });
    expect(importResultNotice({ ...RESULT, errors: ['CSV file not found: x.csv'] }, 'chrome')).toEqual(
      { tone: 'error', message: 'CSV file not found: x.csv' },
    );
  });
});

function renderImport(overrides: Parameters<typeof createMockApi>[0] = {}) {
  const api = createMockApi(overrides);
  const showStatus = vi.fn();
  const onBack = vi.fn();
  const onManage = vi.fn();
  render(
    <ImportScreen
      api={api}
      onBack={onBack}
      onManage={onManage}
      showStatus={showStatus}
    />,
  );
  return { api, showStatus, onBack, onManage };
}

describe('ImportScreen', () => {
  it('browses for a CSV file and imports it with the chosen browser', async () => {
    const { api, showStatus } = renderImport({
      pickCsvFile: vi.fn().mockResolvedValue('/tmp/synthetic-export.csv'),
      importCsv: vi.fn().mockResolvedValue({ ...RESULT, imported: 2 }),
    });
    await userEvent.click(screen.getByRole('button', { name: 'Browse' }));
    expect(screen.getByLabelText('Path to exported CSV file')).toHaveValue(
      '/tmp/synthetic-export.csv',
    );

    await userEvent.click(screen.getByRole('button', { name: 'Firefox' }));
    await userEvent.click(screen.getByRole('button', { name: 'Import' }));
    expect(api.importCsv).toHaveBeenCalledWith('/tmp/synthetic-export.csv', 'firefox');
    expect(showStatus).toHaveBeenCalledWith('success', 'Imported 2 Firefox passwords');
  });

  it('reports import errors and chooser failures', async () => {
    const { showStatus } = renderImport({
      pickCsvFile: vi
        .fn()
        .mockRejectedValue(new ApiError('ERROR', 'Could not open the file chooser')),
      importCsv: vi.fn().mockRejectedValue(new ApiError('VAULT_UNREADABLE', 'Vault is locked')),
    });
    await userEvent.click(screen.getByRole('button', { name: 'Browse' }));
    await waitFor(() =>
      expect(showStatus).toHaveBeenCalledWith('error', 'Could not open the file chooser'),
    );

    await userEvent.type(screen.getByLabelText('Path to exported CSV file'), '/tmp/missing.csv');
    await userEvent.click(screen.getByRole('button', { name: 'Import' }));
    expect(showStatus).toHaveBeenCalledWith('error', 'Vault is locked');
  });

  it('navigates to imported management and back', async () => {
    const { onBack, onManage } = renderImport();
    await userEvent.click(screen.getByRole('button', { name: 'Manage Imported' }));
    expect(onManage).toHaveBeenCalledTimes(1);
    await userEvent.click(screen.getByRole('button', { name: 'Back' }));
    expect(onBack).toHaveBeenCalledTimes(1);
  });

  it('cancelling the chooser leaves the path unchanged', async () => {
    const { api } = renderImport({ pickCsvFile: vi.fn().mockResolvedValue(null) });
    await userEvent.click(screen.getByRole('button', { name: 'Browse' }));
    expect(api.pickCsvFile).toHaveBeenCalledTimes(1);
    expect(screen.getByLabelText('Path to exported CSV file')).toHaveValue('');
  });
});

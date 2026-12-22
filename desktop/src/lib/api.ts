import { invoke } from '@tauri-apps/api/core';
import { open } from '@tauri-apps/plugin-dialog';
import type { VaultApi } from './types';

export class ApiError extends Error {
  code: string;

  constructor(code: string, message: string) {
    super(message);
    this.name = 'ApiError';
    this.code = code;
  }
}

function normalizeError(error: unknown, fallback: string): ApiError {
  if (error instanceof ApiError) {
    return error;
  }
  if (error && typeof error === 'object') {
    const record = error as { code?: unknown; message?: unknown };
    if (typeof record.message === 'string' && record.message.length > 0) {
      return new ApiError(
        typeof record.code === 'string' ? record.code : 'ERROR',
        record.message,
      );
    }
  }
  if (typeof error === 'string' && error.length > 0) {
    try {
      const parsed = JSON.parse(error) as { code?: unknown; message?: unknown };
      if (typeof parsed.message === 'string') {
        return new ApiError(
          typeof parsed.code === 'string' ? parsed.code : 'ERROR',
          parsed.message,
        );
      }
    } catch {
      return new ApiError('ERROR', error);
    }
  }
  return new ApiError('ERROR', fallback);
}

export function messageOf(error: unknown, fallback: string): string {
  return normalizeError(error, fallback).message;
}

export function codeOf(error: unknown): string {
  if (error && typeof error === 'object' && 'code' in error) {
    const code = (error as { code?: unknown }).code;
    if (typeof code === 'string') {
      return code;
    }
  }
  return 'ERROR';
}

async function call<T>(
  command: string,
  args: Record<string, unknown> | undefined,
  fallback: string,
): Promise<T> {
  try {
    return await invoke<T>(command, args);
  } catch (error) {
    throw normalizeError(error, fallback);
  }
}

export const api: VaultApi = {
  status: () => call('vault_status', undefined, 'Could not inspect the local vault'),

  createVault: (password) =>
    call('create_vault', { password }, 'Could not create the vault'),

  unlockVault: (password) =>
    call('unlock_vault', { password }, 'Could not unlock the vault'),

  lockVault: () => call('lock_vault', undefined, 'Could not lock the vault'),

  listCredentials: (scope) =>
    call('list_credentials', { scope }, 'Could not read vault accounts'),

  getCredential: (scope, key) =>
    call('get_credential', { scope, key }, 'Could not load account'),

  saveCredential: (scope, service, username, password) =>
    call(
      'save_credential',
      { scope, service, username, password },
      'Could not save account',
    ),

  saveNewCredential: (scope, service, username, password) =>
    call(
      'save_new_credential',
      { scope, service, username, password },
      'Could not save account',
    ),

  updateCredential: (scope, oldKey, service, username, password) =>
    call(
      'update_credential',
      { scope, oldKey, service, username, password },
      'Could not update account',
    ),

  deleteCredential: (scope, key) =>
    call('delete_credential', { scope, key }, 'Could not delete account'),

  reorderCredentials: (scope, order) =>
    call('reorder_credentials', { scope, order }, 'Could not save password order'),

  copyCredentialPassword: (scope, key) =>
    call(
      'copy_credential_password',
      { scope, key },
      'Clipboard unavailable',
    ),

  copyGeneratedPassword: (password) =>
    call('copy_generated_password', { password }, 'Clipboard unavailable'),

  openCredentialService: (scope, key) =>
    call(
      'open_credential_service',
      { scope, key },
      'Could not open the website',
    ),

  generatePassword: (length, options) =>
    call('generate_password', { length, options }, 'Could not generate a password'),

  importCsv: (path, browser) =>
    call('import_csv', { path, browser }, 'Could not import the CSV file'),

  pickCsvFile: async () => {
    try {
      const selected = await open({
        multiple: false,
        directory: false,
        title: 'Select browser password export',
        filters: [
          { name: 'CSV files', extensions: ['csv'] },
          { name: 'All files', extensions: ['*'] },
        ],
      });
      return typeof selected === 'string' ? selected : null;
    } catch (error) {
      throw normalizeError(error, 'Could not open the file chooser');
    }
  },

  checkForUpdate: () =>
    call('check_for_update', undefined, 'Could not check for updates'),

  installUpdate: () =>
    call('install_update', undefined, 'Could not install the update'),

  quitApp: () => call('quit_app', undefined, 'Could not close VaultPass'),
};

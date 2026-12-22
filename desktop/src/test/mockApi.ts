import { vi } from 'vitest';
import type {
  CredentialDetail,
  CredentialScope,
  CredentialSummary,
  GeneratedPassword,
  ImportResult,
  PasswordOptions,
  UpdateInfo,
  VaultApi,
  VaultStatus,
} from '../lib/types';

export interface MockApi extends VaultApi {
  status: ReturnType<typeof vi.fn<VaultApi['status']>>;
  createVault: ReturnType<typeof vi.fn<VaultApi['createVault']>>;
  unlockVault: ReturnType<typeof vi.fn<VaultApi['unlockVault']>>;
  lockVault: ReturnType<typeof vi.fn<VaultApi['lockVault']>>;
  listCredentials: ReturnType<typeof vi.fn<VaultApi['listCredentials']>>;
  getCredential: ReturnType<typeof vi.fn<VaultApi['getCredential']>>;
  saveCredential: ReturnType<typeof vi.fn<VaultApi['saveCredential']>>;
  saveNewCredential: ReturnType<typeof vi.fn<VaultApi['saveNewCredential']>>;
  updateCredential: ReturnType<typeof vi.fn<VaultApi['updateCredential']>>;
  deleteCredential: ReturnType<typeof vi.fn<VaultApi['deleteCredential']>>;
  reorderCredentials: ReturnType<typeof vi.fn<VaultApi['reorderCredentials']>>;
  copyCredentialPassword: ReturnType<typeof vi.fn<VaultApi['copyCredentialPassword']>>;
  copyGeneratedPassword: ReturnType<typeof vi.fn<VaultApi['copyGeneratedPassword']>>;
  openCredentialService: ReturnType<typeof vi.fn<VaultApi['openCredentialService']>>;
  generatePassword: ReturnType<typeof vi.fn<VaultApi['generatePassword']>>;
  importCsv: ReturnType<typeof vi.fn<VaultApi['importCsv']>>;
  pickCsvFile: ReturnType<typeof vi.fn<VaultApi['pickCsvFile']>>;
  checkForUpdate: ReturnType<typeof vi.fn<VaultApi['checkForUpdate']>>;
  installUpdate: ReturnType<typeof vi.fn<VaultApi['installUpdate']>>;
  quitApp: ReturnType<typeof vi.fn<VaultApi['quitApp']>>;
}

export function createMockApi(overrides: Partial<VaultApi> = {}): MockApi {
  const api: MockApi = {
    status: vi.fn<VaultApi['status']>(() =>
      Promise.resolve<{ vaultExists: boolean; unlocked: boolean }>({
        vaultExists: true,
        unlocked: false,
      }),
    ),
    createVault: vi.fn<VaultApi['createVault']>(() =>
      Promise.resolve<VaultStatus>({ vaultExists: true, unlocked: true }),
    ),
    unlockVault: vi.fn<VaultApi['unlockVault']>(() => Promise.resolve(true)),
    lockVault: vi.fn<VaultApi['lockVault']>(() => Promise.resolve()),
    listCredentials: vi.fn<VaultApi['listCredentials']>(() =>
      Promise.resolve<CredentialSummary[]>([]),
    ),
    getCredential: vi.fn<
      (scope: CredentialScope, key: string) => Promise<CredentialDetail>
    >((_scope, key) =>
      Promise.resolve({
        key,
        service: key,
        username: '',
        password: '',
      }),
    ),
    saveCredential: vi.fn<VaultApi['saveCredential']>(() => Promise.resolve()),
    saveNewCredential: vi.fn<
      (
        scope: CredentialScope,
        service: string,
        username: string,
        password: string,
      ) => Promise<CredentialSummary>
    >((_scope, service, username) =>
      Promise.resolve({ key: service, service, username }),
    ),
    updateCredential: vi.fn<
      (
        scope: CredentialScope,
        oldKey: string,
        service: string,
        username: string,
        password: string,
      ) => Promise<string | null>
    >((_scope, _oldKey, service) => Promise.resolve(service)),
    deleteCredential: vi.fn<VaultApi['deleteCredential']>(() =>
      Promise.resolve(true),
    ),
    reorderCredentials: vi.fn<VaultApi['reorderCredentials']>(() =>
      Promise.resolve(),
    ),
    copyCredentialPassword: vi.fn<VaultApi['copyCredentialPassword']>(() =>
      Promise.resolve(),
    ),
    copyGeneratedPassword: vi.fn<VaultApi['copyGeneratedPassword']>(() =>
      Promise.resolve(),
    ),
    openCredentialService: vi.fn<VaultApi['openCredentialService']>((_scope, key) =>
      Promise.resolve(`https://${key}`),
    ),
    generatePassword: vi.fn<
      (length: number, options: PasswordOptions) => Promise<GeneratedPassword>
    >((length) =>
      Promise.resolve({ password: 'a'.repeat(length), strength: 100 }),
    ),
    importCsv: vi.fn<VaultApi['importCsv']>(() =>
      Promise.resolve<ImportResult>({
        imported: 0,
        duplicates: 0,
        invalid: 0,
        errors: [],
        entries: [],
      }),
    ),
    pickCsvFile: vi.fn<VaultApi['pickCsvFile']>(() => Promise.resolve(null)),
    checkForUpdate: vi.fn<VaultApi['checkForUpdate']>(() =>
      Promise.resolve<UpdateInfo>({
        available: false,
        currentVersion: '0.1.0',
        version: '0.1.0',
        notes: null,
      }),
    ),
    installUpdate: vi.fn<VaultApi['installUpdate']>(() => Promise.resolve()),
    quitApp: vi.fn<VaultApi['quitApp']>(() => Promise.resolve()),
  };
  return Object.assign(api, overrides) as MockApi;
}

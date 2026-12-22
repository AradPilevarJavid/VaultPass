export type CredentialScope = 'manual' | 'imported';

export interface VaultStatus {
  vaultExists: boolean;
  unlocked: boolean;
}

export interface CredentialSummary {
  key: string;
  service: string;
  username: string;
}

export interface CredentialDetail extends CredentialSummary {
  password: string;
}

export interface PasswordOptions {
  upper: boolean;
  lower: boolean;
  digits: boolean;
  punctuation: boolean;
}

export interface GeneratedPassword {
  password: string;
  strength: number;
}

export interface ImportEntry {
  service: string;
  url: string;
  username: string;
  password: string;
  browser: string;
}

export interface ImportResult {
  imported: number;
  duplicates: number;
  invalid: number;
  errors: string[];
  entries: ImportEntry[];
}

export interface UpdateInfo {
  available: boolean;
  currentVersion: string;
  version: string;
  notes: string | null;
}

export interface VaultApi {
  status(): Promise<VaultStatus>;
  createVault(password: string): Promise<VaultStatus>;
  unlockVault(password: string): Promise<boolean>;
  lockVault(): Promise<void>;
  listCredentials(scope: CredentialScope): Promise<CredentialSummary[]>;
  getCredential(scope: CredentialScope, key: string): Promise<CredentialDetail>;
  saveCredential(
    scope: CredentialScope,
    service: string,
    username: string,
    password: string,
  ): Promise<void>;
  saveNewCredential(
    scope: CredentialScope,
    service: string,
    username: string,
    password: string,
  ): Promise<CredentialSummary>;
  updateCredential(
    scope: CredentialScope,
    oldKey: string,
    service: string,
    username: string,
    password: string,
  ): Promise<string | null>;
  deleteCredential(scope: CredentialScope, key: string): Promise<boolean>;
  reorderCredentials(scope: CredentialScope, order: string[]): Promise<void>;
  copyCredentialPassword(scope: CredentialScope, key: string): Promise<void>;
  copyGeneratedPassword(password: string): Promise<void>;
  openCredentialService(scope: CredentialScope, key: string): Promise<string>;
  generatePassword(length: number, options: PasswordOptions): Promise<GeneratedPassword>;
  importCsv(path: string, browser: string): Promise<ImportResult>;
  pickCsvFile(): Promise<string | null>;
  checkForUpdate(): Promise<UpdateInfo>;
  installUpdate(): Promise<void>;
  quitApp(): Promise<void>;
}

export type StatusTone = 'success' | 'error' | 'warning' | 'info';

export interface StatusNotice {
  tone: StatusTone;
  message: string;
}

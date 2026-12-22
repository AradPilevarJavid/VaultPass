import type { ImportResult, StatusTone } from './types';

export type Browser = 'chrome' | 'firefox';

function titleCase(value: Browser): string {
  return value === 'chrome' ? 'Chrome' : 'Firefox';
}

export function importResultNotice(
  result: ImportResult,
  browser: Browser,
): { tone: StatusTone; message: string } {
  if (result.errors.length > 0) {
    return { tone: 'error', message: result.errors[0] };
  }
  if (result.imported > 0) {
    const passwordWord = result.imported === 1 ? 'password' : 'passwords';
    let message = `Imported ${result.imported} ${titleCase(browser)} ${passwordWord}`;
    if (result.duplicates || result.invalid) {
      const details: string[] = [];
      if (result.duplicates) {
        details.push(
          `${result.duplicates} duplicate${result.duplicates === 1 ? '' : 's'} skipped`,
        );
      }
      if (result.invalid) {
        details.push(`${result.invalid} invalid`);
      }
      message += ` (${details.join(', ')})`;
    }
    return { tone: 'success', message };
  }
  if (result.duplicates > 0) {
    return {
      tone: 'warning',
      message: `All ${result.duplicates} entries were already in the vault`,
    };
  }
  return { tone: 'warning', message: 'No valid passwords found in that CSV file' };
}

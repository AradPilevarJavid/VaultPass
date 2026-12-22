import { describe, expect, it } from 'vitest';
import { ApiError, codeOf, messageOf } from '../lib/api';

describe('api error helpers', () => {
  it('reads structured, stringified, and plain errors', () => {
    expect(messageOf(new ApiError('LOCKED', 'Vault is locked'), 'fallback')).toBe(
      'Vault is locked',
    );
    expect(messageOf({ code: 'X', message: 'structured' }, 'fallback')).toBe('structured');
    expect(
      messageOf(JSON.stringify({ code: 'Y', message: 'stringified' }), 'fallback'),
    ).toBe('stringified');
    expect(messageOf('plain failure', 'fallback')).toBe('plain failure');
    expect(messageOf(null, 'fallback')).toBe('fallback');
  });

  it('reads error codes and falls back to ERROR', () => {
    expect(codeOf(new ApiError('NO_VAULT', 'x'))).toBe('NO_VAULT');
    expect(codeOf({ code: 'DUP' })).toBe('DUP');
    expect(codeOf('x')).toBe('ERROR');
  });
});

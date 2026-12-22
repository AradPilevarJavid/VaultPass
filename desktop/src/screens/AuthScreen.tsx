import { useEffect, useState, type FormEvent } from 'react';
import { codeOf, messageOf } from '../lib/api';
import type { StatusNotice, VaultApi } from '../lib/types';
import { StatusBanner } from '../components/StatusBanner';
import { DialMark, VaultDial } from '../components/VaultDial';

interface AuthScreenProps {
  api: VaultApi;
  initialVaultExists: boolean;
  initialNotice?: StatusNotice | null;
  onAuthenticated: (message: string) => void;
}

type AuthMode = 'login' | 'setup';

function charLength(value: string): number {
  return [...value].length;
}

export function AuthScreen({
  api,
  initialVaultExists,
  initialNotice = null,
  onAuthenticated,
}: AuthScreenProps) {
  const [mode, setMode] = useState<AuthMode>('login');
  const [vaultExists, setVaultExists] = useState(initialVaultExists);
  const [masterPassword, setMasterPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showMaster, setShowMaster] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [notice, setNotice] = useState<StatusNotice | null>(initialNotice);
  const [busy, setBusy] = useState(false);
  const [dialState, setDialState] = useState<'locked' | 'turning' | 'unlocked'>('locked');

  useEffect(() => {
    if (initialNotice) {
      setNotice(initialNotice);
    }
  }, [initialNotice]);

  const switchMode = (next: AuthMode) => {
    setMode(next);
    setMasterPassword('');
    setConfirmPassword('');
    setShowMaster(false);
    setShowConfirm(false);
    setNotice(null);
    setDialState('locked');
  };

  const handleLogin = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (busy) {
      return;
    }
    setNotice(null);
    if (!masterPassword) {
      setNotice({ tone: 'error', message: 'Enter your master password' });
      return;
    }
    setBusy(true);
    setDialState('turning');
    try {
      const unlocked = await api.unlockVault(masterPassword);
      if (unlocked) {
        setDialState('unlocked');
        setBusy(false);
        onAuthenticated('Login successful');
        return;
      }
      setDialState('locked');
      setNotice({ tone: 'error', message: 'Wrong master password' });
    } catch (error) {
      setDialState('locked');
      if (codeOf(error) === 'NO_VAULT') {
        setVaultExists(false);
        setNotice({ tone: 'warning', message: 'No vault found. Create one.' });
      } else {
        setNotice({
          tone: 'error',
          message: messageOf(error, 'Vault files are unreadable; nothing was modified'),
        });
      }
    } finally {
      setBusy(false);
    }
  };

  const handleSetup = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (busy) {
      return;
    }
    setNotice(null);
    if (charLength(masterPassword) < 4) {
      setNotice({
        tone: 'error',
        message: 'Master password must be at least 4 characters',
      });
      return;
    }
    if (masterPassword !== confirmPassword) {
      setNotice({ tone: 'error', message: 'Passwords do not match' });
      return;
    }
    setBusy(true);
    setDialState('turning');
    try {
      await api.createVault(masterPassword);
      setDialState('unlocked');
      setVaultExists(true);
      setBusy(false);
      onAuthenticated('Vault created successfully');
    } catch (error) {
      setDialState('locked');
      setNotice({
        tone: 'error',
        message: messageOf(
          error,
          'Vault files already exist or are unreadable; refusing to overwrite',
        ),
      });
      setBusy(false);
    }
  };

  const isSetup = mode === 'setup';

  return (
    <main className="auth-screen">
      <section className="auth-brand" aria-label="VaultPass">
        <div className="brand-lockup">
          <span className="brand-glyph">
            <DialMark size={28} />
          </span>
          <span className="brand-name">VaultPass</span>
        </div>

        <div className="dial-stage">
          <VaultDial state={dialState} size={236} />
        </div>

        <div className="brand-copy">
          <h1>Your vault stays on this machine.</h1>
          <p>
            Credentials are encrypted at rest. There is no account, server, or
            sync service.
          </p>
        </div>
        <span className="brand-foot">Local vault · Version 0.1.0</span>
      </section>

      <section className="auth-panel">
        <div className="auth-card">
          <header className="auth-head">
            <h2>{isSetup ? 'Create a master password' : 'Unlock your vault'}</h2>
            <p>
              {isSetup
                ? 'This password encrypts every saved login. It cannot be recovered.'
                : 'One master password opens the encrypted vault on this device.'}
            </p>
          </header>

          <StatusBanner notice={notice} />

          {isSetup ? (
            <form className="auth-form" onSubmit={handleSetup} noValidate>
              <div className="field">
                <label htmlFor="auth-master">Master password</label>
                <div className="secret-input">
                  <input
                    id="auth-master"
                    className="mono-input"
                    type={showMaster ? 'text' : 'password'}
                    value={masterPassword}
                    onChange={(event) => setMasterPassword(event.target.value)}
                    dir="auto"
                    autoFocus
                    autoComplete="new-password"
                    maxLength={128}
                    disabled={busy}
                    placeholder="At least 4 characters"
                  />
                  <button
                    type="button"
                    className="reveal-button"
                    onClick={() => setShowMaster((value) => !value)}
                    aria-label={`${showMaster ? 'Hide' : 'Show'} master password`}
                    aria-pressed={showMaster}
                  >
                    {showMaster ? 'Hide' : 'Show'}
                  </button>
                </div>
              </div>

              <div className="field">
                <label htmlFor="auth-confirm">Confirm password</label>
                <div className="secret-input">
                  <input
                    id="auth-confirm"
                    className="mono-input"
                    type={showConfirm ? 'text' : 'password'}
                    value={confirmPassword}
                    onChange={(event) => setConfirmPassword(event.target.value)}
                    dir="auto"
                    autoComplete="new-password"
                    maxLength={128}
                    disabled={busy}
                    placeholder="Repeat master password"
                  />
                  <button
                    type="button"
                    className="reveal-button"
                    onClick={() => setShowConfirm((value) => !value)}
                    aria-label={`${showConfirm ? 'Hide' : 'Show'} confirmation password`}
                    aria-pressed={showConfirm}
                  >
                    {showConfirm ? 'Hide' : 'Show'}
                  </button>
                </div>
              </div>

              <button className="button button-primary auth-submit" type="submit" disabled={busy}>
                {busy ? 'Creating...' : 'Create Vault'}
              </button>
              <button
                className="button button-quiet auth-switch"
                type="button"
                onClick={() => switchMode('login')}
                disabled={busy}
              >
                Back to unlock
              </button>
            </form>
          ) : (
            <form className="auth-form" onSubmit={handleLogin} noValidate>
              <div className="field">
                <label htmlFor="auth-master">Master password</label>
                <div className="secret-input">
                  <input
                    id="auth-master"
                    className="mono-input"
                    type={showMaster ? 'text' : 'password'}
                    value={masterPassword}
                    onChange={(event) => setMasterPassword(event.target.value)}
                    dir="auto"
                    autoFocus
                    autoComplete="current-password"
                    maxLength={128}
                    disabled={busy}
                    placeholder="Enter master password"
                  />
                  <button
                    type="button"
                    className="reveal-button"
                    onClick={() => setShowMaster((value) => !value)}
                    aria-label={`${showMaster ? 'Hide' : 'Show'} master password`}
                    aria-pressed={showMaster}
                  >
                    {showMaster ? 'Hide' : 'Show'}
                  </button>
                </div>
              </div>

              <button className="button button-primary auth-submit" type="submit" disabled={busy}>
                {busy ? 'Unlocking...' : 'Unlock'}
              </button>

              {!vaultExists && (
                <div className="no-vault">
                  <p>No vault found on this machine.</p>
                  <button
                    className="button button-secondary"
                    type="button"
                    onClick={() => switchMode('setup')}
                    disabled={busy}
                  >
                    Create Vault
                  </button>
                </div>
              )}
            </form>
          )}
        </div>
      </section>
    </main>
  );
}

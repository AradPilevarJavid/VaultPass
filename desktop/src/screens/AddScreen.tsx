import { useRef, useState, type FormEvent } from 'react';
import { messageOf } from '../lib/api';
import type { StatusTone, VaultApi } from '../lib/types';
import { ArrowLeftIcon, LockIcon } from '../components/Icons';
import { SecretField } from '../components/StatusBanner';

interface AddScreenProps {
  api: VaultApi;
  initialPassword?: string | null;
  onBack: () => void;
  showStatus: (tone: StatusTone, message: string) => void;
}

export function AddScreen({
  api,
  initialPassword = null,
  onBack,
  showStatus,
}: AddScreenProps) {
  const [service, setService] = useState('');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState(initialPassword ?? '');
  const [showPassword, setShowPassword] = useState(false);
  const [busy, setBusy] = useState(false);
  const serviceRef = useRef<HTMLInputElement>(null);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (busy) {
      return;
    }
    const cleanedService = service.trim();
    const cleanedUsername = username.trim();
    if (!cleanedService || !password) {
      showStatus('error', 'Service and password are required');
      return;
    }
    setBusy(true);
    try {
      await api.saveCredential('manual', cleanedService, cleanedUsername, password);
      setService('');
      setUsername('');
      setPassword('');
      setShowPassword(false);
      showStatus('success', `Saved '${cleanedService}'`);
      serviceRef.current?.focus();
    } catch (error) {
      showStatus(
        'error',
        messageOf(error, 'Vault data is unreadable; nothing was saved'),
      );
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="screen add-screen" aria-labelledby="add-heading">
      <header className="screen-header">
        <h1 id="add-heading">Add New Password</h1>
        <p>Saved credentials stay in your manual vault, separate from browser imports.</p>
      </header>

      <div className="panel form-panel">
        <form className="stack-form" onSubmit={handleSubmit} noValidate>
          <div className="field">
            <label htmlFor="add-service">Service name</label>
            <input
              id="add-service"
              ref={serviceRef}
              type="text"
              value={service}
              onChange={(event) => setService(event.target.value)}
              dir="auto"
              autoFocus
              disabled={busy}
              placeholder="e.g. example.com"
              autoComplete="off"
              spellCheck={false}
            />
          </div>

          <div className="field">
            <label htmlFor="add-username">Username</label>
            <input
              id="add-username"
              type="text"
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              dir="auto"
              disabled={busy}
              placeholder="Email or username"
              autoComplete="off"
              spellCheck={false}
            />
          </div>

          <SecretField
            id="add-password"
            label="Password"
            value={password}
            onChange={setPassword}
            visible={showPassword}
            onToggleVisible={() => setShowPassword((value) => !value)}
            disabled={busy}
            autoComplete="new-password"
            placeholder="Password"
          >
            {initialPassword && password === initialPassword && (
              <p className="field-hint">
                <LockIcon size={14} /> Filled from the generator. It stays masked until
                you choose Show.
              </p>
            )}
          </SecretField>

          <div className="form-actions">
            <button className="button button-primary" type="submit" disabled={busy}>
              {busy ? 'Saving...' : 'Save'}
            </button>
            <button
              className="button button-secondary"
              type="button"
              onClick={onBack}
              disabled={busy}
            >
              <ArrowLeftIcon size={17} />
              Back
            </button>
          </div>
        </form>
      </div>
    </section>
  );
}

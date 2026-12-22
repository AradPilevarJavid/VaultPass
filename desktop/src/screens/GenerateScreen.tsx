import { useState, type FormEvent } from 'react';
import { messageOf } from '../lib/api';
import type { PasswordOptions, StatusTone, VaultApi } from '../lib/types';
import { ArrowLeftIcon, CopyIcon, KeyIcon } from '../components/Icons';

interface GenerateScreenProps {
  api: VaultApi;
  onBack: () => void;
  onSaveToVault: (password: string) => void;
  showStatus: (tone: StatusTone, message: string) => void;
}

const TOGGLES: Array<{
  key: keyof PasswordOptions;
  label: string;
  short: string;
}> = [
  { key: 'upper', label: 'Uppercase A to Z', short: 'ABC' },
  { key: 'lower', label: 'Lowercase a to z', short: 'abc' },
  { key: 'digits', label: 'Digits 0 to 9', short: '123' },
  { key: 'punctuation', label: 'Symbols and punctuation', short: '!@#' },
];

function strengthLabel(strength: number): string {
  if (strength >= 80) {
    return 'Strong';
  }
  if (strength >= 50) {
    return 'Fair';
  }
  return 'Weak';
}

function strengthLevel(strength: number): 'high' | 'medium' | 'low' {
  if (strength >= 80) {
    return 'high';
  }
  if (strength >= 50) {
    return 'medium';
  }
  return 'low';
}

export function GenerateScreen({
  api,
  onBack,
  onSaveToVault,
  showStatus,
}: GenerateScreenProps) {
  const [length, setLength] = useState(16);
  const [options, setOptions] = useState<PasswordOptions>({
    upper: true,
    lower: true,
    digits: true,
    punctuation: true,
  });
  const [generated, setGenerated] = useState('');
  const [strength, setStrength] = useState(0);
  const [busy, setBusy] = useState(false);

  const toggle = (key: keyof PasswordOptions) => {
    setOptions((current) => ({ ...current, [key]: !current[key] }));
  };

  const handleGenerate = async (event?: FormEvent<HTMLFormElement>) => {
    event?.preventDefault();
    if (busy) {
      return;
    }
    setBusy(true);
    try {
      const result = await api.generatePassword(length, options);
      setGenerated(result.password);
      setStrength(result.strength);
    } catch (error) {
      showStatus('error', messageOf(error, 'Could not generate a password'));
    } finally {
      setBusy(false);
    }
  };

  const handleCopy = async () => {
    if (!generated || busy) {
      return;
    }
    try {
      await api.copyGeneratedPassword(generated);
      showStatus('success', 'Copied to clipboard');
    } catch (error) {
      showStatus('error', messageOf(error, 'Clipboard unavailable'));
    }
  };

  return (
    <section className="screen generate-screen" aria-labelledby="generate-heading">
      <header className="screen-header">
        <h1 id="generate-heading">Generate Password</h1>
        <p>Built in Rust with the operating system random source. Nothing leaves this device.</p>
      </header>

      <div className="panel generator-panel">
        <form className="stack-form" onSubmit={handleGenerate}>
          <div className="field">
            <div className="field-label-row">
              <label htmlFor="gen-length">Length</label>
              <output htmlFor="gen-length" className="value-readout">
                {length} characters
              </output>
            </div>
            <input
              id="gen-length"
              className="range-input"
              type="range"
              min={4}
              max={32}
              step={1}
              value={length}
              onChange={(event) => setLength(Number(event.target.value))}
              disabled={busy}
            />
            <div className="range-scale" aria-hidden="true">
              <span>4</span>
              <span>32</span>
            </div>
          </div>

          <fieldset className="toggle-fieldset">
            <legend>Include</legend>
            <div className="toggle-grid">
              {TOGGLES.map((toggleOption) => (
                <button
                  key={toggleOption.key}
                  type="button"
                  className="toggle-button"
                  aria-pressed={options[toggleOption.key]}
                  aria-label={toggleOption.label}
                  onClick={() => toggle(toggleOption.key)}
                  disabled={busy}
                >
                  <span className="toggle-short">{toggleOption.short}</span>
                  <span className="toggle-name">{toggleOption.label}</span>
                </button>
              ))}
            </div>
          </fieldset>

          <div className="generated-block">
            <span className="field-label-row">
              <span className="label-text">Result</span>
              <span className="generated-state">
                {generated ? strengthLabel(strength) : 'Not generated yet'}
              </span>
            </span>
            <output
              className={`generated-value${generated ? '' : ' is-empty'}`}
              aria-live="polite"
              dir="ltr"
            >
              {generated || 'Choose options, then generate.'}
            </output>
            <div className="strength-row">
              <div
                className="strength-track"
                role="progressbar"
                aria-label="Password strength"
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={strength}
              >
                <span
                  className="strength-fill"
                  data-level={strengthLevel(strength)}
                  style={{ width: `${strength}%` }}
                />
              </div>
              <span className="strength-value">{strength} / 100</span>
            </div>
          </div>

          <div className="form-actions">
            <button className="button button-primary" type="submit" disabled={busy}>
              <KeyIcon size={17} />
              {busy ? 'Generating...' : 'Generate'}
            </button>
            <button
              className="button button-secondary"
              type="button"
              onClick={handleCopy}
              disabled={!generated || busy}
            >
              <CopyIcon size={17} />
              Copy
            </button>
            <button
              className="button button-secondary"
              type="button"
              onClick={() => generated && onSaveToVault(generated)}
              disabled={!generated || busy}
            >
              Save to Vault
            </button>
            <button
              className="button button-quiet push-right"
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

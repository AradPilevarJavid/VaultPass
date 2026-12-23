import { useState } from 'react';
import { messageOf } from '../lib/api';
import type { StatusTone, UpdateInfo, VaultApi } from '../lib/types';
import { ArrowLeftIcon } from '../components/Icons';

interface AboutScreenProps {
  api: VaultApi;
  onBack: () => void;
  showStatus: (tone: StatusTone, message: string) => void;
}

export function AboutScreen({ api, onBack, showStatus }: AboutScreenProps) {
  const [update, setUpdate] = useState<UpdateInfo | null>(null);
  const [checking, setChecking] = useState(false);
  const [installing, setInstalling] = useState(false);

  const handleCheck = async () => {
    if (checking || installing) {
      return;
    }
    setChecking(true);
    try {
      const info = await api.checkForUpdate();
      setUpdate(info);
      if (info.available) {
        showStatus('info', `Version ${info.version} is available`);
      } else {
        showStatus('success', 'VaultPass is up to date');
      }
    } catch (error) {
      showStatus('error', messageOf(error, 'Could not check for updates'));
    } finally {
      setChecking(false);
    }
  };

  const handleInstall = async () => {
    if (checking || installing) {
      return;
    }
    setInstalling(true);
    try {
      await api.installUpdate();
      showStatus('info', 'Update installed. Restarting VaultPass...');
    } catch (error) {
      showStatus('error', messageOf(error, 'Could not install the update'));
      setInstalling(false);
    }
  };

  return (
    <section className="screen about-screen" aria-labelledby="about-heading">
      <header className="screen-header">
        <h1 id="about-heading">About VaultPass</h1>
      </header>

      <div className="panel about-panel" tabIndex={0} aria-label="About details">
        <article className="about-copy">
          <h2>VaultPass 0.1.1</h2>
          <p>
            VaultPass is a password management application built to provide a simple
            and secure way to store and manage credentials. All vault data is stored
            locally and encrypted. Credentials are decrypted only while the vault is
            unlocked.
          </p>

          <h3>Developed by</h3>
          <p>
            Arad Pilevar Javid
            <br />
            Software Developer, Data scientist, Network engineer
          </p>

          <h3>Security</h3>
          <ul>
            <li>Local encrypted password storage</li>
            <li>Master password protection</li>
            <li>PBKDF2-SHA256 key derivation</li>
            <li>Fernet authenticated encryption</li>
            <li>Atomic file writes</li>
            <li>Passwords are not stored in plaintext</li>
          </ul>

          <h3>Technology</h3>
          <p>Rust · Tauri 2 · React · TypeScript · Vite</p>

          <section className="update-block" aria-label="Updates">
            <h3>Updates</h3>
            <p>
              VaultPass checks public GitHub Releases and verifies a signed update
              before installing it.
            </p>
            <div className="update-actions">
              <button
                className="button button-secondary"
                type="button"
                onClick={() => void handleCheck()}
                disabled={checking || installing}
              >
                {checking ? 'Checking...' : 'Check for updates'}
              </button>
              {update?.available && (
                <button
                  className="button button-primary"
                  type="button"
                  onClick={() => void handleInstall()}
                  disabled={checking || installing}
                >
                  {installing ? 'Installing...' : `Install ${update.version}`}
                </button>
              )}
            </div>
            {update && !update.available && (
              <p className="update-note">
                You are on the latest version ({update.currentVersion}).
              </p>
            )}
            {update?.available && (
              <p className="update-note" dir="auto">
                Version {update.version} is available. Current version:{' '}
                {update.currentVersion}.
                {update.notes ? ` ${update.notes}` : ''}
              </p>
            )}
          </section>

          <h3>Version</h3>
          <p>VaultPass 0.1.1</p>
          <p className="about-credit">© 2026 Arad Pilevar Javid — vaultpass.arad@gmail.com</p>
        </article>
      </div>

      <div className="about-actions">
        <button className="button button-secondary" type="button" onClick={onBack}>
          <ArrowLeftIcon size={17} />
          Back
        </button>
      </div>
    </section>
  );
}

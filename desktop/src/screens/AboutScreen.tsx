import { ArrowLeftIcon } from '../components/Icons';

export function AboutScreen({ onBack }: { onBack: () => void }) {
  return (
    <section className="screen about-screen" aria-labelledby="about-heading">
      <header className="screen-header">
        <h1 id="about-heading">About VaultPass</h1>
      </header>

      <div className="panel about-panel" tabIndex={0} aria-label="About details">
        <article className="about-copy">
          <h2>VaultPass 0.1.0</h2>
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

          <h3>Version</h3>
          <p>VaultPass 0.1.0</p>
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

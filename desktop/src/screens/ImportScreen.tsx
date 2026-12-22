import { useState, type FormEvent } from 'react';
import { messageOf } from '../lib/api';
import type { StatusTone, VaultApi } from '../lib/types';
import { importResultNotice, type Browser } from '../lib/importNotice';
import { ArrowLeftIcon, DownloadIcon, FolderIcon, ListIcon } from '../components/Icons';

interface ImportScreenProps {
  api: VaultApi;
  onBack: () => void;
  onManage: () => void;
  showStatus: (tone: StatusTone, message: string) => void;
}

function titleCase(value: Browser): string {
  return value === 'chrome' ? 'Chrome' : 'Firefox';
}

export function ImportScreen({
  api,
  onBack,
  onManage,
  showStatus,
}: ImportScreenProps) {
  const [browser, setBrowser] = useState<Browser>('chrome');
  const [path, setPath] = useState('');
  const [busy, setBusy] = useState(false);
  const [browsing, setBrowsing] = useState(false);

  const handleBrowse = async () => {
    if (browsing || busy) {
      return;
    }
    setBrowsing(true);
    try {
      const selected = await api.pickCsvFile();
      if (selected) {
        setPath(selected);
      }
    } catch (error) {
      showStatus('error', messageOf(error, 'Could not open the file chooser'));
    } finally {
      setBrowsing(false);
    }
  };

  const handleImport = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (busy) {
      return;
    }
    setBusy(true);
    try {
      const result = await api.importCsv(path.trim(), browser);
      const notice = importResultNotice(result, browser);
      showStatus(notice.tone, notice.message);
    } catch (error) {
      showStatus('error', messageOf(error, 'Could not import the CSV file'));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="screen import-screen" aria-labelledby="import-heading">
      <header className="screen-header">
        <h1 id="import-heading">Import Browser Passwords</h1>
        <p>
          Export passwords as CSV from Chrome or Firefox, select the file, then import.
          Imported logins stay in their own collection.
        </p>
      </header>

      <div className="panel import-panel">
        <form className="stack-form" onSubmit={handleImport} noValidate>
          <fieldset className="browser-fieldset">
            <legend>Export source</legend>
            <div className="segmented-control">
              {(['chrome', 'firefox'] as const).map((value) => (
                <button
                  key={value}
                  type="button"
                  className="segment-button"
                  aria-pressed={browser === value}
                  onClick={() => setBrowser(value)}
                  disabled={busy}
                >
                  {titleCase(value)}
                </button>
              ))}
            </div>
          </fieldset>

          <div className="field">
            <label htmlFor="import-path">Path to exported CSV file</label>
            <div className="path-input-row">
              <input
                id="import-path"
                type="text"
                value={path}
                onChange={(event) => setPath(event.target.value)}
                dir="auto"
                disabled={busy}
                placeholder="Leave empty for Downloads/vaultpass-browser-passwords.csv"
                spellCheck={false}
                autoComplete="off"
              />
              <button
                type="button"
                className="button button-secondary"
                onClick={handleBrowse}
                disabled={busy || browsing}
              >
                <FolderIcon size={17} />
                {browsing ? 'Opening...' : 'Browse'}
              </button>
            </div>
            <p className="field-hint">
              CSV exports contain plaintext passwords. Delete the export after importing.
            </p>
          </div>

          <div className="form-actions">
            <button className="button button-primary" type="submit" disabled={busy}>
              <DownloadIcon size={17} />
              {busy ? 'Importing...' : 'Import'}
            </button>
            <button
              type="button"
              className="button button-secondary"
              onClick={onManage}
              disabled={busy}
            >
              <ListIcon size={17} />
              Manage Imported
            </button>
            <button
              type="button"
              className="button button-quiet push-right"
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

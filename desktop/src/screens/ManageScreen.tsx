import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type FormEvent,
} from 'react';
import { codeOf, messageOf } from '../lib/api';
import type {
  CredentialScope,
  CredentialSummary,
  StatusTone,
  VaultApi,
} from '../lib/types';
import {
  ArrowLeftIcon,
  ChevronDownIcon,
  ChevronUpIcon,
  CopyIcon,
  ExternalLinkIcon,
  SearchIcon,
  TrashIcon,
} from '../components/Icons';
import { SecretField } from '../components/StatusBanner';

interface ManageScreenProps {
  api: VaultApi;
  scope: CredentialScope;
  onBack: () => void;
  showStatus: (tone: StatusTone, message: string) => void;
}

export function ManageScreen({
  api,
  scope,
  onBack,
  showStatus,
}: ManageScreenProps) {
  const isImported = scope === 'imported';
  const prefix = isImported ? 'Imported vault data is unreadable' : 'Vault data is unreadable';

  const [summaries, setSummaries] = useState<CredentialSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [query, setQuery] = useState('');
  const [selectedKey, setSelectedKey] = useState<string | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [service, setService] = useState('');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [busy, setBusy] = useState(false);

  const mountedRef = useRef(true);
  const listRequestRef = useRef(0);
  const detailRequestRef = useRef(0);

  const clearDetail = useCallback(() => {
    detailRequestRef.current += 1;
    setSelectedKey(null);
    setService('');
    setUsername('');
    setPassword('');
    setShowPassword(false);
    setDetailLoading(false);
  }, []);

  const loadList = useCallback(async (): Promise<CredentialSummary[] | null> => {
    const requestId = ++listRequestRef.current;
    setLoading(true);
    try {
      const items = await api.listCredentials(scope);
      if (!mountedRef.current || requestId !== listRequestRef.current) {
        return null;
      }
      setSummaries(items);
      setLoadError(null);
      setLoading(false);
      return items;
    } catch (error) {
      if (!mountedRef.current || requestId !== listRequestRef.current) {
        return null;
      }
      const message = messageOf(error, `${prefix}; changes are disabled`);
      setSummaries([]);
      setLoadError(message);
      setLoading(false);
      clearDetail();
      showStatus('error', message);
      return null;
    }
  }, [api, clearDetail, prefix, scope, showStatus]);

  useEffect(() => {
    mountedRef.current = true;
    void loadList();
    return () => {
      mountedRef.current = false;
      listRequestRef.current += 1;
      detailRequestRef.current += 1;
    };
  }, [loadList]);

  const loadDetail = useCallback(
    async (key: string) => {
      const requestId = ++detailRequestRef.current;
      setSelectedKey(key);
      setService('');
      setUsername('');
      setPassword('');
      setShowPassword(false);
      setDetailLoading(true);
      try {
        const detail = await api.getCredential(scope, key);
        if (!mountedRef.current || requestId !== detailRequestRef.current) {
          return;
        }
        setService(detail.service);
        setUsername(detail.username);
        setPassword(detail.password);
        setDetailLoading(false);
      } catch (error) {
        if (!mountedRef.current || requestId !== detailRequestRef.current) {
          return;
        }
        detailRequestRef.current += 1;
        setSelectedKey(null);
        setService('');
        setUsername('');
        setPassword('');
        setShowPassword(false);
        setDetailLoading(false);
        showStatus('error', messageOf(error, `${prefix}; could not load account`));
      }
    },
    [api, prefix, scope, showStatus],
  );

  const refreshAfterMutation = useCallback(
    async (selectKey: string | null) => {
      setQuery('');
      const items = await loadList();
      if (!items) {
        return;
      }
      if (selectKey && items.some((item) => item.key === selectKey)) {
        await loadDetail(selectKey);
      } else {
        clearDetail();
      }
    },
    [clearDetail, loadDetail, loadList],
  );

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    if (!needle) {
      return summaries;
    }
    return summaries.filter(
      (item) =>
        item.service.toLowerCase().includes(needle) ||
        item.username.toLowerCase().includes(needle),
    );
  }, [query, summaries]);

  const handleQueryChange = (value: string) => {
    setQuery(value);
    clearDetail();
  };

  const handleMove = async (fullIndex: number, delta: -1 | 1) => {
    if (query.trim() || busy || loadError) {
      return;
    }
    const targetIndex = fullIndex + delta;
    if (fullIndex < 0 || targetIndex < 0 || targetIndex >= summaries.length) {
      return;
    }
    const next = [...summaries];
    const [moved] = next.splice(fullIndex, 1);
    next.splice(targetIndex, 0, moved);
    setBusy(true);
    try {
      await api.reorderCredentials(
        scope,
        next.map((item) => item.key),
      );
      if (!mountedRef.current) {
        return;
      }
      setSummaries(next);
      showStatus(
        'success',
        isImported ? 'Imported password order saved' : 'Password order saved',
      );
    } catch (error) {
      showStatus(
        'error',
        messageOf(
          error,
          isImported
            ? 'Could not save imported password order'
            : 'Could not save password order',
        ),
      );
    } finally {
      if (mountedRef.current) {
        setBusy(false);
      }
    }
  };

  const handleOpen = async (key: string) => {
    if (busy || loadError) {
      return;
    }
    try {
      const url = await api.openCredentialService(scope, key);
      showStatus('success', `Opened ${url}`);
    } catch (error) {
      const code = codeOf(error);
      showStatus(
        code === 'INVALID_URL' ? 'warning' : 'error',
        messageOf(
          error,
          code === 'INVALID_URL'
            ? 'This service does not contain a website address'
            : 'Could not open the website',
        ),
      );
    }
  };

  const handleCopy = async () => {
    if (!selectedKey) {
      showStatus('warning', 'Select a service from the list');
      return;
    }
    if (busy || loadError) {
      return;
    }
    try {
      await api.copyCredentialPassword(scope, selectedKey);
      if (isImported) {
        showStatus('success', 'Copied password to clipboard');
      } else {
        const selected = summaries.find((item) => item.key === selectedKey);
        const serviceName = selected?.service || selectedKey;
        const usernameName = selected?.username || '(none)';
        showStatus(
          'success',
          `Copied password for ${serviceName} service and ${usernameName} username`,
        );
      }
    } catch (error) {
      showStatus('error', messageOf(error, 'Clipboard unavailable'));
    }
  };

  const handleDelete = async () => {
    if (!selectedKey) {
      showStatus('warning', 'Select a service from the list');
      return;
    }
    if (busy || loadError) {
      return;
    }
    const deletedKey = selectedKey;
    setBusy(true);
    try {
      const deleted = await api.deleteCredential(scope, deletedKey);
      if (deleted) {
        showStatus('success', `Deleted '${deletedKey}'`);
        setQuery('');
        clearDetail();
        await loadList();
      } else {
        showStatus(
          'error',
          isImported ? 'Error deleting imported service' : 'Error deleting service',
        );
      }
    } catch (error) {
      showStatus(
        'error',
        messageOf(
          error,
          isImported
            ? 'Imported vault data is unreadable; nothing was deleted'
            : 'Vault data is unreadable; nothing was deleted',
        ),
      );
    } finally {
      if (mountedRef.current) {
        setBusy(false);
      }
    }
  };

  const handleSave = async (event?: FormEvent<HTMLFormElement>) => {
    event?.preventDefault();
    if (busy || loadError) {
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
      if (!selectedKey) {
        if (isImported) {
          showStatus('warning', 'Select an account from the list');
          return;
        }
        const saved = await api.saveNewCredential(
          scope,
          cleanedService,
          cleanedUsername,
          password,
        );
        showStatus('success', `Saved '${cleanedService}'`);
        await refreshAfterMutation(saved.key);
        return;
      }
      const updatedKey = await api.updateCredential(
        scope,
        selectedKey,
        cleanedService,
        cleanedUsername,
        password,
      );
      if (!updatedKey) {
        showStatus('error', 'That service and username already exist');
        return;
      }
      showStatus('success', `Updated '${cleanedService}'`);
      await refreshAfterMutation(updatedKey);
    } catch (error) {
      showStatus(
        'error',
        messageOf(
          error,
          selectedKey
            ? `${prefix}; nothing was changed`
            : `${prefix}; nothing was saved`,
        ),
      );
    } finally {
      if (mountedRef.current) {
        setBusy(false);
      }
    }
  };

  const handleSaveNew = async () => {
    if (busy || loadError || isImported) {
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
      const saved = await api.saveNewCredential(
        scope,
        cleanedService,
        cleanedUsername,
        password,
      );
      showStatus('success', `Saved '${cleanedService}' as a new password`);
      await refreshAfterMutation(saved.key);
    } catch (error) {
      showStatus('error', messageOf(error, `${prefix}; nothing was saved`));
    } finally {
      if (mountedRef.current) {
        setBusy(false);
      }
    }
  };

  const editorDisabled =
    Boolean(loadError) || busy || detailLoading || (isImported && !selectedKey);
  const mutationDisabled = Boolean(loadError) || busy || detailLoading;
  const saveDisabled = mutationDisabled || (isImported && !selectedKey);
  const selectionActionsDisabled = mutationDisabled || !selectedKey;
  const queryActive = query.trim().length > 0;

  const editorTitle = loadError
    ? 'Editing unavailable'
    : detailLoading
      ? 'Loading account...'
      : selectedKey
        ? 'Account details'
        : isImported
          ? 'Select an account to edit'
          : 'New account details';

  const emptyMessage = queryActive
    ? `No accounts match "${query.trim()}".`
    : isImported
      ? 'No imported accounts yet. Import a Chrome or Firefox CSV to populate this collection.'
      : 'No saved passwords yet. Use Save New to add a login to the manual collection.';

  return (
    <section className="screen manage-screen" aria-labelledby="manage-heading">
      <header className="screen-header compact-header">
        <h1 id="manage-heading">
          {isImported ? 'Manage Imported Passwords' : 'Manage Saved Passwords'}
        </h1>
      </header>

      <div className="manage-layout">
        <div className="list-pane">
          <div className="search-field">
            <SearchIcon size={17} />
            <label className="sr-only" htmlFor="manage-search">
              {isImported ? 'Search imported accounts' : 'Search accounts'}
            </label>
            <input
              id="manage-search"
              type="search"
              value={query}
              onChange={(event) => handleQueryChange(event.target.value)}
              dir="auto"
              placeholder={isImported ? 'Search imported accounts...' : 'Search accounts...'}
              disabled={Boolean(loadError) || busy}
              autoComplete="off"
              spellCheck={false}
            />
          </div>

          <div className="list-frame" aria-busy={loading}>
            {loadError ? (
              <div className="inline-alert" role="alert">
                {loadError}
              </div>
            ) : loading ? (
              <p className="empty-state">Reading vault...</p>
            ) : filtered.length === 0 ? (
              <p className="empty-state">{emptyMessage}</p>
            ) : (
              <ul className="credential-list">
                {filtered.map((item) => {
                  const fullIndex = summaries.findIndex(
                    (summary) => summary.key === item.key,
                  );
                  const selected = selectedKey === item.key;
                  return (
                    <li
                      key={item.key}
                      className={`credential-row${selected ? ' is-selected' : ''}`}
                    >
                      <button
                        type="button"
                        className="credential-select"
                        aria-pressed={selected}
                        onClick={() => void loadDetail(item.key)}
                        disabled={Boolean(loadError) || busy}
                      >
                        <span className="credential-service" dir="auto">
                          {item.service}
                        </span>
                        <span className="credential-username" dir="auto">
                          Username: {item.username || '(none)'}
                        </span>
                      </button>
                      <div className="row-actions">
                        <button
                          type="button"
                          className="icon-button"
                          aria-label={`Move ${item.service} up`}
                          title={
                            queryActive
                              ? 'Clear search to reorder'
                              : 'Move up'
                          }
                          onClick={() => void handleMove(fullIndex, -1)}
                          disabled={
                            mutationDisabled ||
                            queryActive ||
                            fullIndex <= 0
                          }
                        >
                          <ChevronUpIcon size={16} />
                        </button>
                        <button
                          type="button"
                          className="icon-button"
                          aria-label={`Move ${item.service} down`}
                          title={
                            queryActive
                              ? 'Clear search to reorder'
                              : 'Move down'
                          }
                          onClick={() => void handleMove(fullIndex, 1)}
                          disabled={
                            mutationDisabled ||
                            queryActive ||
                            fullIndex < 0 ||
                            fullIndex >= summaries.length - 1
                          }
                        >
                          <ChevronDownIcon size={16} />
                        </button>
                        <button
                          type="button"
                          className="icon-button"
                          aria-label={`Open website for ${item.service}`}
                          title="Open website"
                          onClick={() => void handleOpen(item.key)}
                          disabled={mutationDisabled}
                        >
                          <ExternalLinkIcon size={16} />
                        </button>
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>

          <div className="list-footer">
            <button
              type="button"
              className="button button-secondary"
              onClick={onBack}
              disabled={busy}
            >
              <ArrowLeftIcon size={17} />
              Back
            </button>
            <span className="list-count">
              {loading || loadError
                ? '\u00a0'
                : `${filtered.length} of ${summaries.length} accounts`}
            </span>
          </div>
        </div>

        <div className="editor-panel panel">
          <div className="editor-head">
            <h2>{editorTitle}</h2>
            {detailLoading && <span className="loading-dot">Reading...</span>}
          </div>

          <form className="stack-form editor-form" onSubmit={handleSave} noValidate>
            <div className="field">
              <label htmlFor="manage-service">Service name</label>
              <input
                id="manage-service"
                type="text"
                value={service}
                onChange={(event) => setService(event.target.value)}
                dir="auto"
                disabled={editorDisabled}
                placeholder="Service name"
                autoComplete="off"
                spellCheck={false}
              />
            </div>

            <div className="field">
              <label htmlFor="manage-username">Username</label>
              <input
                id="manage-username"
                type="text"
                value={username}
                onChange={(event) => setUsername(event.target.value)}
                dir="auto"
                disabled={editorDisabled}
                placeholder="Username"
                autoComplete="off"
                spellCheck={false}
              />
            </div>

            <SecretField
              id="manage-password"
              label="Password"
              value={password}
              onChange={setPassword}
              visible={showPassword}
              onToggleVisible={() => setShowPassword((value) => !value)}
              disabled={editorDisabled}
              autoComplete="off"
              placeholder="Password"
            />

            <div className="editor-actions">
              <button
                type="submit"
                className="button button-primary"
                disabled={saveDisabled}
              >
                Save
              </button>
              {!isImported && (
                <button
                  type="button"
                  className="button button-secondary"
                  onClick={() => void handleSaveNew()}
                  disabled={mutationDisabled}
                >
                  Save New
                </button>
              )}
              <button
                type="button"
                className="button button-secondary"
                onClick={() => void handleCopy()}
                disabled={selectionActionsDisabled}
              >
                <CopyIcon size={16} />
                Copy Pass
              </button>
            </div>

            <div className="editor-danger-row">
              <button
                type="button"
                className="button button-danger"
                onClick={() => void handleDelete()}
                disabled={selectionActionsDisabled}
              >
                <TrashIcon size={16} />
                Delete
              </button>
              {selectedKey && (
                <span className="key-readout" title="Stored record key">
                  Record: <span dir="auto">{selectedKey}</span>
                </span>
              )}
            </div>
          </form>
        </div>
      </div>
    </section>
  );
}

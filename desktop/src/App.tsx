import { useCallback, useEffect, useRef, useState } from 'react';
import { api as realApi, messageOf } from './lib/api';
import type { StatusNotice, StatusTone, VaultApi } from './lib/types';
import { AppShell, type AppScreen } from './components/AppShell';
import { VaultDial } from './components/VaultDial';
import { AuthScreen } from './screens/AuthScreen';
import { MainMenu } from './screens/MainMenu';
import { AddScreen } from './screens/AddScreen';
import { ManageScreen } from './screens/ManageScreen';
import { GenerateScreen } from './screens/GenerateScreen';
import { ImportScreen } from './screens/ImportScreen';
import { AboutScreen } from './screens/AboutScreen';

interface AppProps {
  api?: VaultApi;
}

type Phase = 'booting' | 'ready';

const BACK_PARENT: Partial<Record<AppScreen, AppScreen>> = {
  add: 'main',
  manage: 'main',
  generate: 'main',
  import: 'main',
  imported: 'import',
  about: 'main',
};

const STATUS_DURATION_MS = 6000;

function BootScreen() {
  return (
    <main className="boot-screen" aria-label="Opening VaultPass">
      <VaultDial state="locked" size={150} />
      <p>Opening VaultPass</p>
    </main>
  );
}

export default function App({ api: apiOverride }: AppProps = {}) {
  const client = apiOverride ?? realApi;
  const [phase, setPhase] = useState<Phase>('booting');
  const [screen, setScreen] = useState<AppScreen>('auth');
  const [vaultExists, setVaultExists] = useState(false);
  const [authNotice, setAuthNotice] = useState<StatusNotice | null>(null);
  const [notice, setNotice] = useState<StatusNotice | null>(null);
  const [addSeed, setAddSeed] = useState<string | null>(null);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const showStatus = useCallback((tone: StatusTone, message: string) => {
    setNotice({ tone, message });
    if (timerRef.current) {
      clearTimeout(timerRef.current);
    }
    timerRef.current = setTimeout(() => {
      setNotice(null);
      timerRef.current = null;
    }, STATUS_DURATION_MS);
  }, []);

  useEffect(() => {
    return () => {
      if (timerRef.current) {
        clearTimeout(timerRef.current);
      }
    };
  }, []);

  useEffect(() => {
    let active = true;
    client
      .status()
      .then((status) => {
        if (!active) {
          return;
        }
        setVaultExists(status.vaultExists);
        setPhase('ready');
      })
      .catch((error) => {
        if (!active) {
          return;
        }
        setVaultExists(false);
        setAuthNotice({
          tone: 'error',
          message: messageOf(error, 'Could not inspect the local vault'),
        });
        setPhase('ready');
      });
    return () => {
      active = false;
    };
  }, [client]);

  const navigate = useCallback(
    (next: AppScreen, options?: { addPassword?: string | null }) => {
      if (next === 'add') {
        setAddSeed(options?.addPassword ?? null);
      }
      if (next === 'auth') {
        setAddSeed(null);
      }
      setNotice(null);
      setScreen(next);
    },
    [],
  );

  const handleAuthenticated = useCallback(
    (message: string) => {
      setVaultExists(true);
      setAddSeed(null);
      setScreen('main');
      showStatus('success', message);
    },
    [showStatus],
  );

  const handleLock = useCallback(async () => {
    try {
      await client.lockVault();
    } catch (error) {
      setAuthNotice({
        tone: 'error',
        message: messageOf(error, 'Could not lock the vault'),
      });
    }
    setVaultExists(true);
    setAddSeed(null);
    setNotice(null);
    setScreen('auth');
  }, [client]);

  const handleQuit = useCallback(async () => {
    try {
      await client.quitApp();
    } catch (error) {
      showStatus('error', messageOf(error, 'Could not close VaultPass'));
    }
  }, [client, showStatus]);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (phase !== 'ready') {
        return;
      }
      if (event.key === 'Escape') {
        if (screen === 'auth' || screen === 'main') {
          if (document.activeElement instanceof HTMLElement) {
            document.activeElement.blur();
          }
          return;
        }
        const parent = BACK_PARENT[screen];
        if (parent) {
          event.preventDefault();
          navigate(parent);
        }
        return;
      }
      if (
        screen === 'main' &&
        event.altKey &&
        !event.ctrlKey &&
        !event.metaKey &&
        !event.shiftKey
      ) {
        const destination: Partial<Record<string, AppScreen>> = {
          m: 'manage',
          g: 'generate',
          i: 'import',
          a: 'about',
        };
        const key = event.key.toLowerCase();
        if (destination[key]) {
          event.preventDefault();
          navigate(destination[key] as AppScreen);
        } else if (key === 'q') {
          event.preventDefault();
          void handleQuit();
        }
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [handleQuit, navigate, phase, screen]);

  if (phase === 'booting') {
    return <BootScreen />;
  }

  if (screen === 'auth') {
    return (
      <AuthScreen
        api={client}
        initialVaultExists={vaultExists}
        initialNotice={authNotice}
        onAuthenticated={handleAuthenticated}
      />
    );
  }

  return (
    <AppShell
      screen={screen}
      notice={notice}
      onNavigate={(next) => navigate(next)}
      onLock={() => void handleLock()}
      onQuit={() => void handleQuit()}
    >
      {screen === 'main' && (
        <MainMenu
          onAdd={() => navigate('add')}
          onManage={() => navigate('manage')}
          onGenerate={() => navigate('generate')}
          onImport={() => navigate('import')}
          onAbout={() => navigate('about')}
          onQuit={() => void handleQuit()}
        />
      )}

      {screen === 'add' && (
        <AddScreen
          api={client}
          initialPassword={addSeed}
          onBack={() => navigate('main')}
          showStatus={showStatus}
        />
      )}

      {screen === 'manage' && (
        <ManageScreen
          key="manual"
          api={client}
          scope="manual"
          onBack={() => navigate('main')}
          showStatus={showStatus}
        />
      )}

      {screen === 'imported' && (
        <ManageScreen
          key="imported"
          api={client}
          scope="imported"
          onBack={() => navigate('import')}
          showStatus={showStatus}
        />
      )}

      {screen === 'generate' && (
        <GenerateScreen
          api={client}
          onBack={() => navigate('main')}
          onSaveToVault={(password) => navigate('add', { addPassword: password })}
          showStatus={showStatus}
        />
      )}

      {screen === 'import' && (
        <ImportScreen
          api={client}
          onBack={() => navigate('main')}
          onManage={() => navigate('imported')}
          showStatus={showStatus}
        />
      )}

      {screen === 'about' && (
        <AboutScreen
          api={client}
          onBack={() => navigate('main')}
          showStatus={showStatus}
        />
      )}
    </AppShell>
  );
}

import type { ReactNode } from 'react';
import type { StatusNotice } from '../lib/types';
import {
  DownloadIcon,
  InfoIcon,
  KeyIcon,
  ListIcon,
  LockIcon,
  PlusIcon,
  PowerIcon,
  UnlockIcon,
} from './Icons';
import { DialMark } from './VaultDial';
import { StatusBanner } from './StatusBanner';

export type AppScreen =
  | 'auth'
  | 'main'
  | 'add'
  | 'manage'
  | 'generate'
  | 'import'
  | 'imported'
  | 'about';

interface AppShellProps {
  screen: AppScreen;
  notice: StatusNotice | null;
  onNavigate: (screen: AppScreen) => void;
  onLock: () => void;
  onQuit: () => void;
  children: ReactNode;
}

const NAV_ITEMS = [
  {
    id: 'add',
    label: 'Add password',
    icon: PlusIcon,
    activeFor: ['add'],
  },
  {
    id: 'manage',
    label: 'Manage passwords',
    icon: ListIcon,
    activeFor: ['manage'],
  },
  {
    id: 'generate',
    label: 'Generate password',
    icon: KeyIcon,
    activeFor: ['generate'],
  },
  {
    id: 'import',
    label: 'Import browser',
    icon: DownloadIcon,
    activeFor: ['import', 'imported'],
  },
  {
    id: 'about',
    label: 'About VaultPass',
    icon: InfoIcon,
    activeFor: ['about'],
  },
] as const;

export function AppShell({
  screen,
  notice,
  onNavigate,
  onLock,
  onQuit,
  children,
}: AppShellProps) {
  return (
    <div className="app-shell">
      <aside className="sidebar" aria-label="Vault navigation">
        <button
          type="button"
          className="sidebar-brand"
          onClick={() => onNavigate('main')}
          aria-label="VaultPass overview"
          title="VaultPass overview"
        >
          <span className="sidebar-brand-mark">
            <DialMark size={28} />
          </span>
          <span className="sidebar-brand-text">
            <span className="sidebar-brand-name">VaultPass</span>
            <span className="sidebar-brand-sub">Local vault</span>
          </span>
        </button>

        <nav className="sidebar-nav" aria-label="Screens">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = (item.activeFor as readonly string[]).includes(screen);
            return (
              <button
                key={item.id}
                type="button"
                className={`nav-item${active ? ' is-active' : ''}`}
                onClick={() => onNavigate(item.id)}
                aria-current={active ? 'page' : undefined}
                aria-label={item.label}
                title={item.label}
              >
                <Icon size={19} />
                <span className="nav-label">{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="sidebar-foot">
          <div className="session-state">
            <UnlockIcon size={17} />
            <span className="session-copy">
              <span className="session-title">Unlocked</span>
              <span className="session-sub">This session only</span>
            </span>
          </div>
          <button
            type="button"
            className="sidebar-action"
            onClick={onLock}
            aria-label="Lock vault"
            title="Lock vault"
          >
            <LockIcon size={18} />
            <span>Lock vault</span>
          </button>
          <button
            type="button"
            className="sidebar-action sidebar-quit"
            onClick={onQuit}
            aria-label="Quit VaultPass"
            title="Quit VaultPass"
          >
            <PowerIcon size={18} />
            <span>Quit</span>
          </button>
        </div>
      </aside>

      <main className="workspace">
        <StatusBanner notice={notice} />
        <div className="screen-stage">{children}</div>
      </main>
    </div>
  );
}

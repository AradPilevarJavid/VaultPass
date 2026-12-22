import {
  ChevronRightIcon,
  DownloadIcon,
  InfoIcon,
  KeyIcon,
  ListIcon,
  PlusIcon,
  PowerIcon,
} from '../components/Icons';

interface MainMenuProps {
  onAdd: () => void;
  onManage: () => void;
  onGenerate: () => void;
  onImport: () => void;
  onAbout: () => void;
  onQuit: () => void;
}

const ACTIONS = [
  {
    id: 'add',
    title: 'Add a password',
    description: 'Store a service, username, and password in the encrypted vault.',
    icon: PlusIcon,
  },
  {
    id: 'manage',
    title: 'Manage saved passwords',
    description: 'Search, reveal, edit, reorder, copy, or delete stored logins.',
    icon: ListIcon,
  },
  {
    id: 'generate',
    title: 'Generate a password',
    description: 'Choose length and character sets, check strength, then save it.',
    icon: KeyIcon,
  },
  {
    id: 'import',
    title: 'Import browser passwords',
    description: 'Bring in a Chrome or Firefox CSV export as a separate collection.',
    icon: DownloadIcon,
  },
  {
    id: 'about',
    title: 'About VaultPass',
    description: 'Read how the local vault works, its limits, and version details.',
    icon: InfoIcon,
  },
  {
    id: 'quit',
    title: 'Quit VaultPass',
    description: 'Clear the unlocked session and close the application.',
    icon: PowerIcon,
    danger: true,
  },
] as const;

export function MainMenu({
  onAdd,
  onManage,
  onGenerate,
  onImport,
  onAbout,
  onQuit,
}: MainMenuProps) {
  const handlers = {
    add: onAdd,
    manage: onManage,
    generate: onGenerate,
    import: onImport,
    about: onAbout,
    quit: onQuit,
  };

  return (
    <section className="screen main-screen" aria-labelledby="main-heading">
      <header className="screen-header">
        <h1 id="main-heading">Vault</h1>
        <p>
          Passwords are decrypted for this session only. Copies are written to the
          system clipboard when you ask.
        </p>
      </header>

      <div className="action-ledger" role="list" aria-label="Vault actions">
        {ACTIONS.map((action) => {
          const Icon = action.icon;
          return (
            <div className="action-row" role="listitem" key={action.id}>
              <button
                type="button"
                className={`action-button${'danger' in action && action.danger ? ' action-danger' : ''}`}
                onClick={handlers[action.id]}
              >
                <span className="action-icon">
                  <Icon size={21} />
                </span>
                <span className="action-text">
                  <span className="action-title">{action.title}</span>
                  <span className="action-description">{action.description}</span>
                </span>
                <span className="action-chevron">
                  <ChevronRightIcon size={18} />
                </span>
              </button>
            </div>
          );
        })}
      </div>
    </section>
  );
}

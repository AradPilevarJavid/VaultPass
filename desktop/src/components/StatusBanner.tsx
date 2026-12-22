import type { ReactNode } from 'react';
import { AlertIcon, CheckIcon, InfoIcon } from './Icons';
import type { StatusNotice } from '../lib/types';

export function StatusBanner({ notice }: { notice: StatusNotice | null }) {
  if (!notice) {
    return <div className="status-slot" aria-hidden="true" />;
  }
  const Icon =
    notice.tone === 'success' || notice.tone === 'info' ? CheckIcon : AlertIcon;
  return (
    <div
      className={`status-banner status-${notice.tone}`}
      role={notice.tone === 'error' || notice.tone === 'warning' ? 'alert' : 'status'}
      aria-live={notice.tone === 'error' ? 'assertive' : 'polite'}
    >
      <Icon size={17} />
      <span dir="auto">{notice.message}</span>
    </div>
  );
}

export function SecretField({
  id,
  label,
  value,
  onChange,
  visible,
  onToggleVisible,
  autoFocus,
  disabled,
  autoComplete,
  maxLength,
  placeholder,
  children,
  namedAction,
}: {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  visible: boolean;
  onToggleVisible: () => void;
  autoFocus?: boolean;
  disabled?: boolean;
  autoComplete?: string;
  maxLength?: number;
  placeholder?: string;
  children?: ReactNode;
  namedAction?: boolean;
}) {
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <div className="secret-input">
        <input
          id={id}
          type={visible ? 'text' : 'password'}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          dir="auto"
          autoFocus={autoFocus}
          disabled={disabled}
          autoComplete={autoComplete}
          maxLength={maxLength}
          placeholder={placeholder}
          spellCheck={false}
          className="mono-input"
        />
        <button
          type="button"
          className="reveal-button"
          onClick={onToggleVisible}
          disabled={disabled}
          aria-label={`${visible ? 'Hide' : 'Show'} ${label.toLowerCase()}`}
          aria-pressed={visible}
        >
          {namedAction ? (visible ? 'Hide' : 'Show') : visible ? 'Hide' : 'Show'}
        </button>
      </div>
      {children}
    </div>
  );
}

export function NoticeIcon({ tone }: { tone: StatusNotice['tone'] }) {
  if (tone === 'info') {
    return <InfoIcon size={17} />;
  }
  return tone === 'success' ? <CheckIcon size={17} /> : <AlertIcon size={17} />;
}

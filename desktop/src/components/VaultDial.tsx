interface VaultDialProps {
  state?: 'locked' | 'turning' | 'unlocked';
  size?: number;
  className?: string;
}

const TICKS = Array.from({ length: 48 }, (_, index) => {
  const angle = (index * 360) / 48;
  const major = index % 4 === 0;
  return { angle, major };
});

export function VaultDial({ state = 'locked', size = 240, className }: VaultDialProps) {
  return (
    <svg
      className={['vault-dial', className].filter(Boolean).join(' ')}
      data-state={state}
      width={size}
      height={size}
      viewBox="0 0 240 240"
      fill="none"
      aria-hidden="true"
      focusable="false"
    >
      <circle cx="120" cy="120" r="112" className="dial-ground" />
      <circle cx="120" cy="120" r="104" className="dial-outer-ring" />
      {TICKS.map(({ angle, major }) => (
        <line
          key={angle}
          x1="120"
          y1={major ? '20' : '22'}
          x2="120"
          y2={major ? '31' : '27'}
          className={major ? 'dial-tick-major' : 'dial-tick-minor'}
          transform={`rotate(${angle} 120 120)`}
        />
      ))}
      <g className="dial-rotor">
        <circle cx="120" cy="120" r="66" className="dial-rotor-face" />
        <circle cx="120" cy="120" r="49" className="dial-rotor-groove" />
        <circle cx="120" cy="120" r="24" className="dial-hub" />
        <path d="M120 45v23" className="dial-pointer-line" />
        <circle cx="120" cy="45" r="4.5" className="dial-pointer-dot" />
        <path d="M120 110v20" className="dial-hub-slot" />
        <circle cx="120" cy="58" r="3" className="dial-notch" />
        <circle cx="120" cy="182" r="3" className="dial-notch" />
        <circle cx="58" cy="120" r="3" className="dial-notch" />
        <circle cx="182" cy="120" r="3" className="dial-notch" />
      </g>
      <path d="M120 2l7 12H113L120 2Z" className="dial-index" />
    </svg>
  );
}

export function DialMark({ size = 30 }: { size?: number }) {
  return (
    <svg
      className="dial-mark"
      width={size}
      height={size}
      viewBox="0 0 32 32"
      fill="none"
      aria-hidden="true"
      focusable="false"
    >
      <circle cx="16" cy="16" r="13.5" stroke="currentColor" strokeWidth="1.8" />
      <circle cx="16" cy="16" r="8.5" stroke="currentColor" strokeWidth="1.2" opacity="0.55" />
      <path d="M16 8v4.2" stroke="currentColor" strokeWidth="2.1" strokeLinecap="round" />
      <circle cx="16" cy="16" r="2.6" stroke="currentColor" strokeWidth="1.5" />
    </svg>
  );
}

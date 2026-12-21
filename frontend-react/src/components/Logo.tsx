type LogoProps = { compact?: boolean }

export function Logo({ compact = false }: LogoProps) {
  return (
    <div className="brand" aria-label="Knowly">
      <svg className="brand-mark" viewBox="0 0 40 40" role="img" aria-label="Knowly logo">
        <rect x="3" y="3" width="34" height="34" rx="9" fill="#173F5F" />
        <path d="M12 11h9.5c4.1 0 7.5 3.4 7.5 7.5S25.6 26 21.5 26H12V11Z" fill="none" stroke="#fff" strokeWidth="2.2" />
        <path d="M16 15.5v6.8M21 15.5l-5 3.4 5 3.4" fill="none" stroke="#74B8F7" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
        <circle cx="29" cy="29" r="4" fill="#7DD3C7" stroke="#173F5F" strokeWidth="2" />
      </svg>
      {!compact && <span>Knowly</span>}
    </div>
  )
}

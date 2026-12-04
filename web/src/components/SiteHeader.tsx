import Link from "next/link";

export function SiteHeader() {
  return (
    <header className="header">
      <Link href="/" className="brand" aria-label="Observatorio de Decretos, inicio">
        <svg width="30" height="30" viewBox="0 0 30 30" fill="none" aria-hidden="true">
          <rect x="3" y="3" width="24" height="24" rx="6" stroke="#0B5C63" strokeWidth="2" />
          <path d="M9 10h12M9 15h12M9 20h7" stroke="#0B5C63" strokeWidth="2" strokeLinecap="round" />
        </svg>
        <span>Observatorio de Decretos</span>
      </Link>
      <nav className="nav" aria-label="Principal">
        <Link href="/">Inicio</Link>
        <Link href="/archivo">Archivo</Link>
        <Link href="/acerca">Acerca de</Link>
      </nav>
    </header>
  );
}

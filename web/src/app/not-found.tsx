import Link from "next/link";

export default function NotFound() {
  return (
    <div className="page">
      <h1 style={{ margin: "0 0 12px", fontSize: 32 }}>No encontramos ese decreto</h1>
      <p className="muted">Puede que el número no exista o que todavía no esté en el archivo.</p>
      <p>
        <Link href="/archivo">Buscar en el archivo</Link>
      </p>
    </div>
  );
}

import { Pool, types } from "pg";

// Keep SQL dates as 'YYYY-MM-DD' strings instead of local-time Date objects.
types.setTypeParser(1082, (v: string) => v);

const g = globalThis as unknown as { __obsPool?: Pool };

/** Read-only pool. In production DATABASE_URL_READONLY uses a role with SELECT only. */
export function pool(): Pool {
  if (!g.__obsPool) {
    const connectionString = process.env.DATABASE_URL_READONLY;
    if (!connectionString) throw new Error("Falta DATABASE_URL_READONLY");
    g.__obsPool = new Pool({ connectionString, max: 5 });
  }
  return g.__obsPool;
}

export async function query<T>(sql: string, params: unknown[] = []): Promise<T[]> {
  const result = await pool().query(sql, params);
  return result.rows as T[];
}

export async function resetPoolForTests(): Promise<void> {
  const p = g.__obsPool;
  g.__obsPool = undefined;
  if (p) await p.end();
}

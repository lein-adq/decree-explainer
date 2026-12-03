import { readFileSync } from "node:fs";
import path from "node:path";
import { Client } from "pg";
import { resetPoolForTests } from "@/lib/db";

const BASE = process.env.TEST_DATABASE_URL ?? "postgresql://postgres:postgres@localhost:5433/observatorio";
const SCHEMA_SQL = readFileSync(path.resolve(__dirname, "../../ingest/src/observatorio/db/schema.sql"), "utf8");
const SEED_SQL = readFileSync(path.resolve(__dirname, "seed.sql"), "utf8");

function withSearchPath(dsn: string, schema: string): string {
  const sep = dsn.includes("?") ? "&" : "?";
  return `${dsn}${sep}options=-csearch_path%3D${schema},public`;
}

/** Fresh schema with the ingest schema and the seed; points DATABASE_URL_READONLY at it. */
export async function setupTestDb(opts: { seed?: boolean } = {}): Promise<{ schema: string; exec: (sql: string) => Promise<void>; teardown: () => Promise<void> }> {
  const schema = `w_${Math.random().toString(36).slice(2, 12)}`;
  const admin = new Client({ connectionString: BASE });
  await admin.connect();
  await admin.query("create extension if not exists vector schema public");
  await admin.query(`create schema ${schema}`);
  await admin.end();

  const dsn = withSearchPath(BASE, schema);
  const client = new Client({ connectionString: dsn });
  await client.connect();
  await client.query(SCHEMA_SQL);
  if (opts.seed !== false) await client.query(SEED_SQL);

  process.env.DATABASE_URL_READONLY = dsn;
  await resetPoolForTests();
  return {
    schema,
    exec: async (sql: string) => {
      await client.query(sql);
    },
    teardown: async () => {
      await resetPoolForTests();
      await client.end();
      const a = new Client({ connectionString: BASE });
      await a.connect();
      await a.query(`drop schema ${schema} cascade`);
      await a.end();
    },
  };
}

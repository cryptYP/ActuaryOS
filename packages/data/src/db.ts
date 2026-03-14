import { drizzle, type NodePgDatabase } from 'drizzle-orm/node-postgres';
import { Pool } from 'pg';
import * as schema from './schema';

export type Database = NodePgDatabase<typeof schema>;

let _db: Database | null = null;

export function getDb(connectionString?: string): Database {
  if (!_db) {
    const pool = new Pool({
      connectionString:
        connectionString ||
        process.env.DATABASE_URL ||
        'postgresql://actuaryos:actuaryos@localhost:5432/actuaryos',
    });
    _db = drizzle(pool, { schema });
  }
  return _db;
}

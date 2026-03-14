import { neon } from '@neondatabase/serverless';
import { drizzle } from 'drizzle-orm/neon-http';

// Use Neon HTTP adapter — works in Vercel serverless without WebSocket
export type Database = ReturnType<typeof drizzle>;

let _db: Database | null = null;

export function getDb(connectionString?: string): Database {
  if (!_db) {
    const url =
      connectionString ||
      process.env.DATABASE_URL ||
      'postgresql://actuaryos:actuaryos@localhost:5432/actuaryos';
    const sql = neon(url);
    _db = drizzle(sql);
  }
  return _db;
}

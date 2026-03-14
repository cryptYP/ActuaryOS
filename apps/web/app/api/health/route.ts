import { proxyToBackend } from '@/lib/server/backend-proxy';

export async function GET() {
  return proxyToBackend('/health');
}

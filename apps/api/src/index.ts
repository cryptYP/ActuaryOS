import { buildServer } from './server.js';
import { buildContext } from './context.js';

async function main() {
  const ctx = await buildContext();
  const server = await buildServer(ctx);

  const address = await server.listen({
    port: ctx.env.PORT,
    host: ctx.env.HOST,
  });

  console.log(`ActuaryOS API running at ${address}`);
}

main().catch((err) => {
  console.error('Failed to start server:', err);
  process.exit(1);
});

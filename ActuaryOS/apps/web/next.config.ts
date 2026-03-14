import type { NextConfig } from 'next';

const config: NextConfig = {
  images: {
    remotePatterns: [
      { protocol: 'https', hostname: 'images.unsplash.com' },
      { protocol: 'https', hostname: 'www.twblocks.com' },
    ],
  },
  transpilePackages: [
    '@actuaryos/types',
    '@actuaryos/core',
    '@actuaryos/data',
    '@actuaryos/config',
    '@actuaryos/actuarial',
    '@actuaryos/ai',
    '@actuaryos/adapters',
  ],
  serverExternalPackages: [
    '@anthropic-ai/sdk',
    'xrpl',
  ],
};

export default config;

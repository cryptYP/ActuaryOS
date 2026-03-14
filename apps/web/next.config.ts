import type { NextConfig } from 'next';

const nextConfig: NextConfig = {
  transpilePackages: ['@actuaryos/types', '@actuaryos/ui'],
};

export default nextConfig;

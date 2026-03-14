'use client';

import { usePathname } from 'next/navigation';
import { useWalletStore } from '@/lib/stores/wallet';
import { truncateAddress } from '@/lib/utils';
import { Wallet, Circle } from 'lucide-react';
import Link from 'next/link';

const PAGE_TITLES: Record<string, string> = {
  '/dashboard': 'Operator Dashboard',
  '/underwrite': 'Underwriting Workspace',
  '/claims': 'Claims & Triggers',
  '/terminal': 'Reserve Terminal',
  '/pools': 'Insurance Pools',
  '/audit': 'Audit Log',
  '/wallet': 'Wallet',
  '/admin': 'Admin Panel',
};

export function Header() {
  const pathname = usePathname();
  const { address, isConnected, network } = useWalletStore();

  const matchedKey = Object.keys(PAGE_TITLES).find((k) =>
    pathname.startsWith(k),
  );
  const title = matchedKey ? PAGE_TITLES[matchedKey] : 'ActuaryOS';

  return (
    <header className="sticky top-0 z-40 flex h-14 items-center justify-between border-b border-neutral-200 bg-white/80 px-6 backdrop-blur-sm">
      <h1 className="text-lg font-semibold text-neutral-900">{title}</h1>
      <Link
        href="/wallet"
        className="flex items-center gap-2 rounded-lg border border-neutral-200 px-3 py-1.5 text-sm transition-colors hover:border-neutral-400 hover:bg-neutral-50"
      >
        <Wallet className="h-4 w-4 text-neutral-400" />
        {isConnected ? (
          <>
            <Circle className="h-2 w-2 fill-emerald-500 text-emerald-500" />
            <span className="font-mono text-xs text-neutral-900">
              {truncateAddress(address!)}
            </span>
            <span className="text-xs text-neutral-400">{network}</span>
          </>
        ) : (
          <span className="text-neutral-500">Connect Wallet</span>
        )}
      </Link>
    </header>
  );
}

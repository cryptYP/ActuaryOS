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

  // Match page title
  const matchedKey = Object.keys(PAGE_TITLES).find((k) =>
    pathname.startsWith(k),
  );
  const title = matchedKey ? PAGE_TITLES[matchedKey] : 'ActuaryOS';

  return (
    <header className="sticky top-0 z-40 flex h-14 items-center justify-between border-b border-border bg-card/80 px-6 backdrop-blur-sm">
      <h1 className="text-lg font-semibold text-foreground">{title}</h1>
      <Link
        href="/wallet"
        className="flex items-center gap-2 rounded-md border border-border px-3 py-1.5 text-sm transition-colors hover:border-primary/40 hover:bg-muted"
      >
        <Wallet className="h-4 w-4 text-muted-foreground" />
        {isConnected ? (
          <>
            <Circle className="h-2 w-2 fill-emerald-400 text-emerald-400" />
            <span className="font-mono text-xs text-foreground">
              {truncateAddress(address!)}
            </span>
            <span className="text-xs text-muted-foreground">{network}</span>
          </>
        ) : (
          <span className="text-muted-foreground">Connect Wallet</span>
        )}
      </Link>
    </header>
  );
}

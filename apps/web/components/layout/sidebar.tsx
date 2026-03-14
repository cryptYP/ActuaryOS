'use client';

import {
  LayoutDashboard,
  FileText,
  AlertTriangle,
  Landmark,
  Layers,
  ScrollText,
  Wallet,
  Settings,
  Shield,
} from 'lucide-react';
import { NavLink } from './nav-link';

const NAV_ITEMS = [
  { href: '/dashboard', icon: <LayoutDashboard className="h-4 w-4" />, label: 'Dashboard' },
  { href: '/underwrite', icon: <FileText className="h-4 w-4" />, label: 'Underwrite' },
  { href: '/claims', icon: <AlertTriangle className="h-4 w-4" />, label: 'Claims' },
  { href: '/terminal', icon: <Landmark className="h-4 w-4" />, label: 'Reserve Terminal' },
  { href: '/pools', icon: <Layers className="h-4 w-4" />, label: 'Pools' },
  { href: '/audit', icon: <ScrollText className="h-4 w-4" />, label: 'Audit Log' },
  { href: '/wallet', icon: <Wallet className="h-4 w-4" />, label: 'Wallet' },
  { href: '/admin', icon: <Settings className="h-4 w-4" />, label: 'Admin' },
];

export function Sidebar() {
  return (
    <aside className="fixed inset-y-0 left-0 z-50 flex w-56 flex-col border-r border-neutral-200 bg-white">
      {/* Logo */}
      <div className="flex h-14 items-center gap-2 border-b border-neutral-200 px-4">
        <Shield className="h-6 w-6 text-black" />
        <span className="text-lg font-bold tracking-tight text-neutral-900">
          Actuary<span className="text-neutral-400">OS</span>
        </span>
      </div>

      {/* Navigation */}
      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
        {NAV_ITEMS.map((item) => (
          <NavLink key={item.href} {...item} />
        ))}
      </nav>

      {/* Footer */}
      <div className="border-t border-neutral-200 px-4 py-3">
        <p className="text-xs text-neutral-400">
          v1.0.0 &middot; Risk Platform
        </p>
      </div>
    </aside>
  );
}

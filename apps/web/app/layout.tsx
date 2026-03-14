import type { Metadata } from 'next';
import './globals.css';
import { Providers } from './providers';
import { AppShell } from './app-shell';

export const metadata: Metadata = {
  title: 'ActuaryOS - The Modern Risk Assessment Platform',
  description:
    'On-chain risk assessment with actuarial-grade modeling, AI-powered underwriting, and multi-chain settlement.',
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="min-h-screen font-sans">
        <Providers>
          <AppShell>{children}</AppShell>
        </Providers>
      </body>
    </html>
  );
}

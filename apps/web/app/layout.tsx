import type { Metadata } from 'next';
import './globals.css';
import { Providers } from './providers';
import { AppShell } from './app-shell';

export const metadata: Metadata = {
  title: 'ActuaryOS - Parametric Insurance Operating System',
  description:
    'On-chain parametric insurance with actuarial-grade risk management, AI-powered underwriting, and XRPL settlement.',
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen font-sans">
        <Providers>
          <AppShell>{children}</AppShell>
        </Providers>
      </body>
    </html>
  );
}

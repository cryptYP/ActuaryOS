import { create } from 'zustand';

interface WalletStore {
  address: string | null;
  network: string;
  isConnected: boolean;
  providerType: string;
  connect: (address: string, network?: string, providerType?: string) => void;
  disconnect: () => void;
}

export const useWalletStore = create<WalletStore>((set) => ({
  address: null,
  network: 'xrpl_testnet',
  isConnected: false,
  providerType: 'demo',
  connect: (address, network = 'xrpl_testnet', providerType = 'demo') =>
    set({ address, network, isConnected: true, providerType }),
  disconnect: () =>
    set({ address: null, isConnected: false, providerType: 'demo' }),
}));

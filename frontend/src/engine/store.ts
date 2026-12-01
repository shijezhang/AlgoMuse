import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';
import type { Params } from './types';

type Theme = 'dark' | 'light' | 'system';
type Preferences = {
  theme: Theme; favorites: string[]; recent: string[]; learned: string[]; experiments: Record<string, {params: Params; seed: number}>;
  setTheme: (theme: Theme) => void; toggleFavorite: (id: string) => void;
  toggleLearned: (id: string) => void;
  visit: (id: string) => void; save: (id: string, params: Params, seed: number) => void;
};

export const usePreferenceStorage = create(()=>({available:true}));

const storage = createJSONStorage<Preferences>(()=>({
  getItem(name) {
    try { return localStorage.getItem(name); }
    catch { usePreferenceStorage.setState({available:false});return null; }
  },
  setItem(name,value) {
    try { localStorage.setItem(name,value); }
    catch { usePreferenceStorage.setState({available:false}); }
  },
  removeItem(name) {
    try { localStorage.removeItem(name); }
    catch { usePreferenceStorage.setState({available:false}); }
  },
}));

export const usePreferences = create<Preferences>()(persist((set) => ({
  theme: 'dark', favorites: [], recent: [], learned: [], experiments: {},
  toggleLearned: (id) => set(({learned}) => ({learned: learned.includes(id) ? learned.filter(item => item !== id) : [...learned,id]})),
  setTheme: (theme) => set({theme}),
  toggleFavorite: (id) => set(({favorites}) => ({favorites: favorites.includes(id) ? favorites.filter(item => item !== id) : [...favorites, id]})),
  visit: (id) => set(({recent}) => ({recent: [id, ...recent.filter(item => item !== id)].slice(0, 10)})),
  save: (id, params, seed) => set(({experiments}) => ({experiments: {...experiments, [id]: {params, seed}}})),
}), { name: 'algorithm-museum-v1', storage }));

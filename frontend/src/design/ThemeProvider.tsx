import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';

export const themes = ['system', 'light', 'dark', 'high-contrast'] as const;
export type Theme = (typeof themes)[number];
export const themeLabels: Record<Theme, string> = {
  system: 'System',
  light: 'Light',
  dark: 'Dark',
  'high-contrast': 'High contrast',
};
const storageKey = 'chieta-data-lab-theme';

export interface ThemePreference {
  theme: Theme;
  setTheme: (theme: Theme) => void;
}

const ThemeContext = createContext<ThemePreference | null>(null);

function readTheme(): Theme {
  try {
    const value = localStorage.getItem(storageKey);
    return themes.find((theme) => theme === value) ?? 'system';
  } catch {
    return 'system';
  }
}

interface ThemeProviderProps {
  children: ReactNode;
  /** Set a preview theme without changing the saved application preference. */
  theme?: Theme;
  persist?: boolean;
}

export function ThemeProvider({
  children,
  theme: previewTheme,
  persist = true,
}: ThemeProviderProps) {
  const [preference, setTheme] = useState<Theme>(() => (persist ? readTheme() : 'system'));
  const theme = previewTheme ?? preference;
  const [systemTheme, setSystemTheme] = useState<'light' | 'dark'>(() =>
    typeof window !== 'undefined' && typeof window.matchMedia === 'function' && window.matchMedia('(prefers-color-scheme: dark)').matches
      ? 'dark'
      : 'light',
  );

  useEffect(() => {
    if (typeof window.matchMedia !== 'function') return;
    const media = window.matchMedia('(prefers-color-scheme: dark)');
    const update = () => setSystemTheme(media.matches ? 'dark' : 'light');
    media.addEventListener('change', update);
    return () => media.removeEventListener('change', update);
  }, []);

  useEffect(() => {
    document.documentElement.dataset.theme = theme === 'system' ? systemTheme : theme;
    document.documentElement.dataset.themePreference = theme;
    if (persist && previewTheme === undefined) {
      try {
        localStorage.setItem(storageKey, theme);
      } catch {
        // Continue with the in-memory preference if storage is unavailable.
      }
    }
  }, [theme, persist, previewTheme, systemTheme]);

  return <ThemeContext.Provider value={{ theme, setTheme }}>{children}</ThemeContext.Provider>;
}

export function useTheme(): ThemePreference {
  const value = useContext(ThemeContext);
  if (value === null) throw new Error('useTheme requires a ThemeProvider.');
  return value;
}

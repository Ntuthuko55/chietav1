/** Core values from the CHIETA design specification (§2.1–2.4). */
export const colours = {
  purple: { 900: '#2A1638', 700: '#432455', 500: '#5B3A70', 200: '#E4D8EC', 50: '#F3EEF7' },
  gold: { 700: '#9C6914', 500: '#C8891E', 300: '#E2B866', 50: '#FBF3E4' },
  teal: { 600: '#0F8A8A' },
  ink: { 1: '#1F1A24', 2: '#4A4452', 3: '#7A7383' },
  line: '#E3DEE8',
  canvas: '#F6F4F8',
  surface: '#FFFFFF',
  dark: { canvas: '#15101A', surface: '#221A2B', text: '#ECE6F2' },
  robot: {
    achieved: { icon: '#1E8E3E', background: '#E6F4EA', text: '#166534' },
    'below-target': { icon: '#E8A317', background: '#FEF4DC', text: '#805209' },
    'nil-achievement': { icon: '#D93025', background: '#FCE8E6', text: '#A2221B' },
    'future-target': { icon: '#1A73E8', background: '#E8F0FE', text: '#164D96' },
  },
} as const;

export type RobotStatusValue = keyof typeof colours.robot;
export const spacing = [0, 2, 4, 8, 12, 16, 20, 24, 32] as const;
export const radius = { input: 6, button: 8, card: 10, modal: 12, sheet: 20 } as const;
export const breakpoints = {
  mobileMax: 480,
  largeMobile: 481,
  tablet: 768,
  laptop: 1024,
  desktop: 1280,
  wideDesktop: 1600,
} as const;
export const typography = {
  display: { size: 32, lineHeight: 40, weight: 800 },
  h1: { size: 20, lineHeight: 28, weight: 750 },
  h2: { size: 15, lineHeight: 22, weight: 700 },
  kpi: { size: 23, lineHeight: 28, weight: 750 },
  body: { size: 13, lineHeight: 20, weight: 400 },
  label: { size: 11, lineHeight: 16, weight: 600 },
  caption: { size: 11, lineHeight: 16, weight: 400 },
  mono: { size: 12, lineHeight: 18, weight: 400 },
} as const;

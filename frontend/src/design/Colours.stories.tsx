import type { Meta, StoryObj } from '@storybook/react';
import { colours } from './tokens';

const samples = {
  'Purple 900': colours.purple[900],
  'Purple 700': colours.purple[700],
  'Purple 500': colours.purple[500],
  'Purple 200': colours.purple[200],
  'Purple 50': colours.purple[50],
  'Gold 700': colours.gold[700],
  'Gold 500': colours.gold[500],
  'Gold 300': colours.gold[300],
  'Gold 50': colours.gold[50],
  'Teal 600': colours.teal[600],
  'Ink 1': colours.ink[1],
  'Ink 2': colours.ink[2],
  'Ink 3': colours.ink[3],
  Line: colours.line,
  Canvas: colours.canvas,
  Surface: colours.surface,
};

function ColourSamples() {
  return (
    <div
      style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit,minmax(110px,1fr))',
        gap: 12,
      }}
    >
      {Object.entries(samples).map(([label, value]) => (
        <div key={label}>
          <div
            aria-hidden="true"
            style={{
              width: '100%',
              height: 56,
              border: '1px solid var(--colour-border)',
              borderRadius: 6,
              background: value,
            }}
          />
          <strong>{label}</strong>
          <br />
          <code>{value}</code>
        </div>
      ))}
    </div>
  );
}

const meta = {
  title: 'Foundations/Colours',
  component: ColourSamples,
  parameters: {
    docs: {
      description: {
        component:
          'Purple defines structure and primary actions. Gold marks emphasis. In components, use the semantic colour aliases so all themes inherit the right values.',
      },
    },
  },
} satisfies Meta<typeof ColourSamples>;
export default meta;
export const Palette: StoryObj<typeof meta> = {};

import type { Meta, StoryObj } from '@storybook/react';
import { Card } from '../components/data-display';

function ElevationSamples() {
  return (
    <div style={{ display: 'grid', gap: 20, padding: 12 }}>
      <Card>Card · flat border</Card>
      <Card style={{ boxShadow: 'var(--shadow-menu)' }}>Menu elevation</Card>
      <Card style={{ boxShadow: 'var(--shadow-modal)' }}>Modal elevation</Card>
    </div>
  );
}

const meta = {
  title: 'Foundations/Elevation',
  component: ElevationSamples,
  parameters: {
    docs: {
      description: {
        component:
          'Reserve elevation for overlays that need to separate from their background. Cards use a subtle outline.',
      },
    },
  },
} satisfies Meta<typeof ElevationSamples>;
export default meta;
export const Levels: StoryObj<typeof meta> = {};

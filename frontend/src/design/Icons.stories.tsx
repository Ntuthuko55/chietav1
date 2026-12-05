import type { Meta, StoryObj } from '@storybook/react';
import {
  ChartNoAxesCombined,
  Database,
  FlaskConical,
  Grid2X2,
  Home,
  ShieldCheck,
  Target,
  WandSparkles,
} from 'lucide-react';
import { Icon } from './icons';

const icons = [
  ['Home', Home],
  ['Catalogue', Database],
  ['Preparation', WandSparkles],
  ['Workbench', ChartNoAxesCombined],
  ['Performance', Target],
  ['Dashboards', Grid2X2],
  ['Experiment Lab', FlaskConical],
  ['Administration', ShieldCheck],
] as const;

function IconSamples() {
  return (
    <div
      style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit,minmax(110px,1fr))',
        gap: 12,
      }}
    >
      {icons.map(([name, glyph]) => (
        <div key={name} style={{ display: 'grid', justifyItems: 'center', gap: 8 }}>
          <Icon icon={glyph} size={24} />
          {name}
        </div>
      ))}
    </div>
  );
}

const meta = {
  title: 'Foundations/Icons',
  component: IconSamples,
  parameters: {
    docs: {
      description: {
        component:
          'Use Lucide glyphs on a 24 px canvas with a 1.8 px stroke. Provide a label and tooltip for icon-only actions.',
      },
    },
  },
} satisfies Meta<typeof IconSamples>;
export default meta;
export const Modules: StoryObj<typeof meta> = {};

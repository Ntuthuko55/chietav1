import type { Meta, StoryObj } from '@storybook/react';
import { typography } from './tokens';

const samples = {
  display: 'Presentation title',
  h1: 'Page title',
  h2: 'Card heading',
  kpi: '12 340',
  body: 'Review the example records below.',
  label: 'FIELD NAME',
  caption: 'Synthetic demonstration values',
  mono: 'SELECT title FROM sample_records',
};

function TypeSamples() {
  return (
    <div style={{ display: 'grid', gap: 12 }}>
      {Object.entries(typography).map(([key, { size, lineHeight, weight }]) => (
        <div key={key}>
          <span className="ds-type-caption">
            {key} · {size}/{lineHeight} · {weight}
          </span>
          <div className={`ds-type-${key}`}>{samples[key as keyof typeof samples]}</div>
        </div>
      ))}
    </div>
  );
}

const meta = {
  title: 'Foundations/Typography',
  component: TypeSamples,
  parameters: {
    docs: {
      description: {
        component:
          'Inter Variable is used for interface text. JetBrains Mono is used for code. Use tabular numerals for aligned quantitative values.',
      },
    },
  },
} satisfies Meta<typeof TypeSamples>;
export default meta;
export const Scale: StoryObj<typeof meta> = {};

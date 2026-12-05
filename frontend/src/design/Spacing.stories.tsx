import type { Meta, StoryObj } from '@storybook/react';
import { spacing, radius } from './tokens';

function SpacingSamples() {
  return (
    <div style={{ display: 'grid', gap: 16 }}>
      <dl style={{ margin: 0 }}>
        {spacing.map((size) => (
          <div key={size} style={{ display: 'flex', gap: 16, alignItems: 'center', minHeight: 28 }}>
            <dt>Space {size}</dt>
            <dd
              style={{
                margin: 0,
                width: size,
                height: 12,
                background: 'var(--colour-action-primary)',
              }}
            />
          </div>
        ))}
      </dl>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12 }}>
        {Object.entries(radius).map(([name, size]) => (
          <div
            key={name}
            style={{
              padding: 12,
              border: '1px solid var(--colour-border-strong)',
              borderRadius: size,
            }}
          >
            {name} · {size} px
          </div>
        ))}
      </div>
    </div>
  );
}

const meta = {
  title: 'Foundations/Spacing',
  component: SpacingSamples,
  parameters: {
    docs: {
      description: {
        component:
          'The shared 4 px rhythm includes a 2 px fine adjustment and fixed input, button, card, modal and sheet radii.',
      },
    },
  },
} satisfies Meta<typeof SpacingSamples>;
export default meta;
export const Scale: StoryObj<typeof meta> = {};

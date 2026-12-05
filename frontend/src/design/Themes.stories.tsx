import type { Meta, StoryObj } from '@storybook/react';
import { Button } from '../components/buttons';
import { Card, RobotStatus } from '../components/data-display';

function ThemeSamples() {
  return (
    <Card style={{ display: 'grid', gap: 12, justifyItems: 'start' }}>
      <h2 className="ds-type-h2" style={{ margin: 0 }}>
        Theme preview
      </h2>
      <p style={{ margin: 0, color: 'var(--colour-muted)' }}>
        The toolbar switches the theme for this canvas.
      </p>
      <RobotStatus status="achieved" />
      <Button>Primary action</Button>
    </Card>
  );
}

const meta = {
  title: 'Foundations/Themes',
  component: ThemeSamples,
  parameters: {
    docs: {
      description: {
        component:
          'Light uses the brand canvas and purple actions. Dark uses the aubergine surfaces. High contrast adds stronger borders, focus treatment and explicit selection indicators.',
      },
    },
  },
} satisfies Meta<typeof ThemeSamples>;
export default meta;
export const Preview: StoryObj<typeof meta> = {};

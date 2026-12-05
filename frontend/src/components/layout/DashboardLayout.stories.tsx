import type { Meta, StoryObj } from '@storybook/react';
import { DashboardLayout } from './index';
import { ExampleHeading, ExamplePane } from './StoryExample';
import { KpiTile } from '../data-display';

const meta = {
  title: 'Layouts/Dashboard',
  component: DashboardLayout,
  parameters: {
    docs: { description: { component: 'T1. KPI group, analysis panes and optional detail area.' } },
  },
} satisfies Meta<typeof DashboardLayout>;

export default meta;

export const Default: StoryObj = {
  render: () => (
    <DashboardLayout
      header={<ExampleHeading>Dashboard layout</ExampleHeading>}
      kpis={
        <>
          <KpiTile label="Sample files" value="42" context="Demonstration only" />
          <KpiTile label="Sample checks" value="20" context="Demonstration only" />
          <KpiTile label="Sample groups" value="7" context="Demonstration only" />
          <KpiTile label="Sample runs" value="3" context="Demonstration only" />
        </>
      }
      details={<ExamplePane>Detail area</ExamplePane>}
    >
      <ExamplePane>Primary analysis</ExamplePane>
      <ExamplePane>Secondary analysis</ExamplePane>
    </DashboardLayout>
  ),
};

import type { Meta, StoryObj } from '@storybook/react';
import { MemoryRouter } from 'react-router-dom';
import { DocumentList, PerformanceCards, ProgrammeTable, RecentItems } from './WorkspacePanels';
import { syntheticDocuments, syntheticPerformance, syntheticWorkspace } from './workspace.fixtures';

const meta = {
  title: 'Modules/Workspace/Documents and performance',
  component: DocumentList,
  decorators: [
    (Story) => (
      <MemoryRouter>
        <Story />
      </MemoryRouter>
    ),
  ],
  args: { data: syntheticDocuments },
} satisfies Meta<typeof DocumentList>;
export default meta;
type Story = StoryObj<typeof meta>;
export const DocumentStatuses: Story = {};
export const Empty: Story = { args: { data: { ...syntheticDocuments, items: [], total: 0 } } };
export const Workspace: Story = {
  render: (args) => (
    <main className="home-dashboard">
      <header className="home-heading">
        <div>
          <p className="home-eyebrow">SYNTHETIC EXAMPLE</p>
          <h1>My workspace</h1>
          <p>Documents, approvals and programme performance.</p>
        </div>
      </header>
      <PerformanceCards data={syntheticPerformance} />
      <div className="home-content-grid">
        <section className="home-panel">
          <header className="home-panel-heading">
            <h2>Programme status</h2>
          </header>
          <ProgrammeTable data={syntheticPerformance} />
        </section>
        <section className="home-panel">
          <header className="home-panel-heading">
            <h2>Tasks and approvals</h2>
          </header>
          <DocumentList {...args} />
        </section>
      </div>
      <section className="home-panel">
        <header className="home-panel-heading">
          <h2>Recently viewed</h2>
        </header>
        <RecentItems items={syntheticWorkspace.recent_items} />
      </section>
    </main>
  ),
};

import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import {
  DashboardLayout,
  CatalogueLayout,
  DetailLayout,
  WizardLayout,
  EditorLayout,
  WorkspaceLayout,
  FocusLayout,
  ResponsiveGrid,
  GridItem,
} from './index';

describe('layout templates', () => {
  it('renders all seven templates and their named slots', () => {
    const header = <h1>Example</h1>;
    render(
      <>
        <DashboardLayout header={header} kpis="KPIs" details="Dashboard detail">
          Dashboard panels
        </DashboardLayout>
        <CatalogueLayout header={header} filters="Catalogue filters" footer="Catalogue footer">
          Catalogue records
        </CatalogueLayout>
        <DetailLayout header={header} tabs="Detail tabs">
          Detail content
        </DetailLayout>
        <WizardLayout
          header={header}
          steps="Wizard steps"
          help="Wizard help"
          footer="Wizard footer"
        >
          Wizard content
        </WizardLayout>
        <EditorLayout header={header} left="Editor left" right="Editor right">
          Editor content
        </EditorLayout>
        <WorkspaceLayout header={header} secondary="Secondary pane">
          Workspace content
        </WorkspaceLayout>
        <FocusLayout aside="Branding">Focused content</FocusLayout>
        <ResponsiveGrid>
          <GridItem desktop={6}>Grid item</GridItem>
        </ResponsiveGrid>
      </>,
    );
    expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(6);
    for (const slot of [
      'KPIs',
      'Catalogue filters',
      'Detail tabs',
      'Wizard steps',
      'Editor left',
      'Secondary pane',
      'Branding',
      'Grid item',
    ]) {
      expect(screen.getByText(slot)).toBeInTheDocument();
    }
  });
});

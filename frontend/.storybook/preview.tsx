import type { Preview } from '@storybook/react';
import { ThemeProvider, type Theme } from '../src/design/theme';
import '../src/design/tokens.css';
import '../src/design/typography.css';
import '../src/components/components.css';
import '../src/app/styles.css';

const preview: Preview = {
  tags: ['autodocs'],
  globalTypes: {
    theme: {
      description: 'CHIETA application theme',
      toolbar: {
        title: 'Theme',
        icon: 'paintbrush',
        dynamicTitle: true,
        items: [
          { value: 'light', title: 'Light' },
          { value: 'dark', title: 'Dark' },
          { value: 'high-contrast', title: 'High contrast' },
        ],
      },
    },
  },
  initialGlobals: { theme: 'light' },
  decorators: [
    (Story, context) => {
      document.documentElement.lang = 'en-ZA';
      return (
        <ThemeProvider theme={context.globals.theme as Theme} persist={false}>
          <Story />
        </ThemeProvider>
      );
    },
  ],
  parameters: {
    a11y: {
      config: { rules: [{ id: 'region', enabled: false }] },
      options: { runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] },
    },
    viewport: {
      viewports: {
        desktop: { name: 'Desktop', styles: { width: '1440px', height: '900px' } },
        tablet: { name: 'Tablet', styles: { width: '820px', height: '1180px' } },
        mobile: { name: 'Mobile', styles: { width: '390px', height: '844px' } },
      },
    },
    options: {
      storySort: { order: ['Foundations', 'Components', 'CHIETA Components', 'Layouts'] },
    },
  },
};

export default preview;

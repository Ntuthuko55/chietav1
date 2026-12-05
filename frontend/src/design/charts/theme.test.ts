import { describe, expect, it } from 'vitest';
import { colours } from '../tokens';
import { getChartTheme, robotChartColours } from './theme';

describe('chart theme', () => {
  it('uses the specified dark text and distinguishes high-contrast series by pattern', () => {
    expect(getChartTheme('dark').textStyle.color).toBe(colours.dark.text);
    expect(getChartTheme('high-contrast').aria.decal.show).toBe(true);
    expect(robotChartColours.achieved).toBe('#1E8E3E');
  });
});

import { describe, expect, it } from 'vitest';
import { parsePerformanceCsv } from './performanceCsv';

describe('parsePerformanceCsv', () => {
  it('reads quoted fields, aliases, blank measurements and thousands separators', () => {
    const rows = parsePerformanceCsv(
      'Programme,Indicator,Unit,Period,Target,Actual\r\n"Skills, access",Learners,people,Q1,"1,250","1,100"\r\n',
    );
    expect(rows).toEqual([
      {
        recordId: 'ROW-1',
        indicatorId: 'ROW-1',
        indicator: 'Learners',
        programme: 'Skills, access',
        unit: 'people',
        financialYear: 'Year not supplied',
        reportingPeriod: 'Q1',
        target: 1250,
        actual: 1100,
      },
    ]);
  });

  it('uses period targets and actuals from APP-style CSVs without combining annual targets', () => {
    const rows = parsePerformanceCsv(
      'financial_year,reporting_period,indicator_id,indicator_name,annual_target,period_target,period_actual\n2026/27,Q1,APP-1,Work placements,100,25,27',
    );

    expect(rows[0]).toMatchObject({
      financialYear: '2026/27',
      reportingPeriod: 'Q1',
      indicatorId: 'APP-1',
      indicator: 'Work placements',
      target: 25,
      actual: 27,
    });
    expect(rows[0].programme).toBe('Programme not supplied');
  });

  it('uses the selected header row and canonical column mappings', () => {
    const rows = parsePerformanceCsv(
      'Synthetic APP extract\nCreated for preview\nFY,Quarter,Code,Measure,Quarter target,Quarter actual\n2026/27,Q2,APP-2,Learners,15,13\n',
      {
        headerRow: 3,
        mappedColumns: {
          0: 'financial_year',
          1: 'reporting_period',
          2: 'indicator_id',
          3: 'indicator_name',
          4: 'period_target',
          5: 'period_actual',
        },
      },
    );

    expect(rows[0]).toMatchObject({
      financialYear: '2026/27',
      reportingPeriod: 'Q2',
      indicatorId: 'APP-2',
      indicator: 'Learners',
      target: 15,
      actual: 13,
    });
  });

  it('keeps blank values unavailable and rejects missing columns or malformed numbers', () => {
    expect(parsePerformanceCsv('programme,target,actual\nTraining,,\n')[0]).toMatchObject({
      target: null,
      actual: null,
    });
    expect(() => parsePerformanceCsv('programme,target\nTraining,4\n')).toThrow(
      /missing required column: actual/,
    );
    expect(() => parsePerformanceCsv('programme,target,actual\nTraining,high,2\n')).toThrow(
      /target must be a number/,
    );
  });

  it('rejects unclosed quoted fields', () => {
    expect(() => parsePerformanceCsv('programme,target,actual\n"Training,4,2')).toThrow(
      /unclosed quoted field/,
    );
  });
});

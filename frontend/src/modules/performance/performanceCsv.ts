export type PerformanceCsvRow = {
  recordId: string;
  indicatorId: string;
  indicator: string;
  programme: string;
  unit: string;
  financialYear: string;
  reportingPeriod: string;
  target: number | null;
  actual: number | null;
};

const MAX_CSV_BYTES = 5 * 1024 * 1024;
const MAX_CSV_ROWS = 2_000;
const aliases = {
  indicatorId: ['indicator_id', 'indicator id', 'indicator code', 'code'],
  indicator: ['indicator', 'indicator_name', 'indicator name', 'measure'],
  programme: [
    'programme',
    'program',
    'programme_name',
    'program_name',
    'programme name',
    'program name',
    'strategic programme',
    'strategic_programme',
  ],
  unit: ['unit', 'measurement_unit', 'measurement unit'],
  financialYear: ['financial_year', 'financial year', 'year'],
  reportingPeriod: ['reporting_period', 'reporting period', 'period', 'quarter'],
  target: ['period_target', 'target', 'target_value', 'annual_target', 'annual target'],
  actual: ['period_actual', 'actual', 'actual_value'],
  recordId: ['record_id', 'record id', 'id'],
} as const;

export type PerformanceCsvParseOptions = {
  headerRow?: number;
  mappedColumns?: Record<number, string>;
};

function readCsvRecords(source: string): string[][] {
  const records: string[][] = [];
  let row: string[] = [];
  let field = '';
  let quoted = false;
  const text = source.replace(/^\uFEFF/, '');

  for (let index = 0; index < text.length; index += 1) {
    const character = text[index];
    if (quoted) {
      if (character === '"' && text[index + 1] === '"') {
        field += '"';
        index += 1;
      } else if (character === '"') {
        quoted = false;
      } else {
        field += character;
      }
    } else if (character === '"' && field === '') {
      quoted = true;
    } else if (character === ',') {
      row.push(field);
      field = '';
    } else if (character === '\n' || character === '\r') {
      if (character === '\r' && text[index + 1] === '\n') index += 1;
      row.push(field);
      records.push(row);
      row = [];
      field = '';
    } else {
      field += character;
    }
  }
  if (quoted) throw new Error('CSV contains an unclosed quoted field.');
  if (row.length > 0 || field !== '') {
    row.push(field);
    records.push(row);
  }
  return records;
}

function numericValue(value: string | undefined, rowNumber: number, label: string): number | null {
  const cleaned = value?.trim().replace(/,/g, '').replace(/%$/, '').trim() ?? '';
  if (!cleaned) return null;
  if (!/^-?(?:\d+(?:\.\d+)?|\.\d+)$/.test(cleaned)) {
    throw new Error(`Row ${rowNumber}: ${label} must be a number or blank.`);
  }
  const parsed = Number(cleaned);
  if (!Number.isFinite(parsed)) throw new Error(`Row ${rowNumber}: ${label} must be finite.`);
  return parsed;
}

export function parsePerformanceCsv(
  source: string,
  options: PerformanceCsvParseOptions = {},
): PerformanceCsvRow[] {
  if (new TextEncoder().encode(source).byteLength > MAX_CSV_BYTES) {
    throw new Error('CSV files must be 5 MiB or smaller.');
  }
  const records = readCsvRecords(source);
  const headerRow = options.headerRow ?? 1;
  if (!Number.isInteger(headerRow) || headerRow < 1 || headerRow >= records.length)
    throw new Error('Choose a valid header row with at least one data row beneath it.');
  const headerIndex = headerRow - 1;
  const dataRecords = records
    .slice(headerRow)
    .map((record, index) => ({ record, rowNumber: headerRow + index + 1 }))
    .filter(({ record }) => record.some((value) => value.trim() !== ''));
  if (!dataRecords.length) throw new Error('CSV needs a header row and at least one data row.');
  if (dataRecords.length > MAX_CSV_ROWS)
    throw new Error('CSV files can contain up to 2,000 data rows.');

  const headers = records[headerIndex].map(
    (header, position) =>
      options.mappedColumns?.[position]?.trim().toLowerCase() || header.trim().toLowerCase(),
  );
  const findColumn = (names: readonly string[]) => {
    for (const name of names) {
      const index = headers.indexOf(name);
      if (index >= 0) return index;
    }
    return -1;
  };
  const columns = Object.fromEntries(
    Object.entries(aliases).map(([key, names]) => [key, findColumn(names)]),
  ) as Record<keyof typeof aliases, number>;
  const missing = (['target', 'actual'] as const).filter((key) => columns[key] < 0);
  if (missing.length)
    throw new Error(
      `CSV is missing required column${missing.length > 1 ? 's' : ''}: ${missing.join(', ')}.`,
    );

  return dataRecords.map(({ record, rowNumber }, index) => {
    const cell = (key: keyof typeof aliases) =>
      columns[key] < 0 ? '' : (record[columns[key]]?.trim() ?? '');
    const programme = cell('programme') || 'Programme not supplied';
    const indicatorId = cell('indicatorId') || `ROW-${index + 1}`;
    return {
      recordId: cell('recordId') || `ROW-${index + 1}`,
      indicatorId,
      indicator: cell('indicator') || indicatorId,
      programme,
      unit: cell('unit') || 'Unit not supplied',
      financialYear: cell('financialYear') || 'Year not supplied',
      reportingPeriod: cell('reportingPeriod') || `Row ${rowNumber}`,
      target: numericValue(cell('target'), rowNumber, 'target'),
      actual: numericValue(cell('actual'), rowNumber, 'actual'),
    };
  });
}

export function readPerformanceCsvFile(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () =>
      typeof reader.result === 'string'
        ? resolve(reader.result)
        : reject(new Error('The selected file could not be read as text.'));
    reader.onerror = () => reject(new Error('The selected file could not be read.'));
    reader.readAsText(file);
  });
}

export const performanceCsvLimits = { maxBytes: MAX_CSV_BYTES, maxRows: MAX_CSV_ROWS };

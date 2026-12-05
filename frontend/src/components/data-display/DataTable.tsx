import {
  flexRender,
  getCoreRowModel,
  getPaginationRowModel,
  getSortedRowModel,
  useReactTable,
  type ColumnDef,
  type RowData,
} from '@tanstack/react-table';
import { ArrowDown, ArrowDownUp, ArrowUp } from 'lucide-react';
import { useId, type ReactNode } from 'react';
import { Icon } from '../../design/icons';
import { Button } from '../buttons';
import { Pagination } from '../navigation';

declare module '@tanstack/react-table' {
  // eslint-disable-next-line @typescript-eslint/no-unused-vars -- Match TanStack's declaration parameters.
  interface ColumnMeta<TData extends RowData, TValue> {
    numeric?: boolean;
    mobileLabel?: string;
  }
}

interface DataTableProps<TData> {
  caption: string;
  data: TData[];
  columns: ColumnDef<TData>[];
  density?: 'comfortable' | 'compact';
  getRowId?: (row: TData, index: number) => string;
  selectedRowId?: string;
  empty?: ReactNode;
  pageSizes?: readonly number[];
  actions?: ReactNode;
}

const defaultPageSizes = [25, 50, 100] as const;

/** Sortable desktop table with stacked rows on mobile. */
export function DataTable<TData>({
  caption,
  data,
  columns,
  density = 'comfortable',
  getRowId,
  selectedRowId,
  empty = 'No rows to display.',
  pageSizes = defaultPageSizes,
  actions,
}: DataTableProps<TData>) {
  const pageSizeId = useId();
  const table = useReactTable({
    data,
    columns,
    getRowId,
    initialState: { pagination: { pageSize: pageSizes[0] ?? 25, pageIndex: 0 } },
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getPaginationRowModel: getPaginationRowModel(),
  });
  const rows = table.getRowModel().rows;
  const pagination = table.getState().pagination;

  return (
    <div className="ds-table-frame" data-density={density}>
      {actions && <div className="ds-table-actions">{actions}</div>}
      <div className="ds-table-scroll">
        <table className="ds-table" role="table">
          <caption>{caption}</caption>
          <thead role="rowgroup">
            {table.getHeaderGroups().map((group) => (
              <tr key={group.id} role="row">
                {group.headers.map((header) => {
                  const sorted = header.column.getIsSorted();
                  const content = flexRender(header.column.columnDef.header, header.getContext());
                  return (
                    <th
                      key={header.id}
                      scope={header.subHeaders.length > 0 ? 'colgroup' : 'col'}
                      colSpan={header.colSpan}
                      role="columnheader"
                      aria-sort={
                        sorted === 'asc'
                          ? 'ascending'
                          : sorted === 'desc'
                            ? 'descending'
                            : undefined
                      }
                      data-numeric={header.column.columnDef.meta?.numeric || undefined}
                    >
                      {header.isPlaceholder ? null : header.column.getCanSort() ? (
                        <Button
                          variant="ghost"
                          size="small"
                          className="ds-table-sort"
                          onClick={header.column.getToggleSortingHandler()}
                        >
                          {content}
                          <Icon
                            icon={
                              sorted === 'asc'
                                ? ArrowUp
                                : sorted === 'desc'
                                  ? ArrowDown
                                  : ArrowDownUp
                            }
                            size={13}
                          />
                        </Button>
                      ) : (
                        content
                      )}
                    </th>
                  );
                })}
              </tr>
            ))}
          </thead>
          <tbody role="rowgroup">
            {rows.length === 0 ? (
              <tr role="row">
                <td
                  role="cell"
                  colSpan={table.getVisibleLeafColumns().length}
                  className="ds-table-empty"
                >
                  {empty}
                </td>
              </tr>
            ) : (
              rows.map((row) => (
                <tr key={row.id} role="row" data-selected={row.id === selectedRowId || undefined}>
                  {row.getVisibleCells().map((cell) => {
                    const { meta, header } = cell.column.columnDef;
                    const mobileLabel =
                      meta?.mobileLabel ?? (typeof header === 'string' ? header : cell.column.id);
                    return (
                      <td key={cell.id} role="cell" data-numeric={meta?.numeric || undefined}>
                        <span className="ds-table-mobile-label">{mobileLabel}</span>
                        <span>{flexRender(cell.column.columnDef.cell, cell.getContext())}</span>
                      </td>
                    );
                  })}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
      {(data.length > pagination.pageSize ||
        pagination.pageIndex > 0 ||
        data.length > (pageSizes[0] ?? 25)) && (
        <div className="ds-table-controls">
          {pageSizes.length > 1 && (
            <label htmlFor={pageSizeId}>
              Rows per page
              <select
                id={pageSizeId}
                className="ds-input"
                value={pagination.pageSize}
                onChange={(event) => table.setPageSize(Number(event.currentTarget.value))}
              >
                {pageSizes.map((size) => (
                  <option key={size} value={size}>
                    {size}
                  </option>
                ))}
              </select>
            </label>
          )}
          <Pagination
            page={pagination.pageIndex + 1}
            pageCount={table.getPageCount()}
            onPageChange={(page) => table.setPageIndex(page - 1)}
            label={`${caption} pagination`}
          />
        </div>
      )}
    </div>
  );
}

import { useId, type ReactNode } from 'react';
import { TriangleAlert } from 'lucide-react';
import { Icon } from '../../design/icons';
import { classes } from '../classes';

export interface FieldDetails {
  label: string;
  hint?: string;
  error?: string;
  className?: string;
}

interface FieldProps extends FieldDetails {
  fieldId: string;
  required?: boolean;
  children: ReactNode;
  labelAsText?: boolean;
}

export function useFieldId(id?: string) {
  const generated = useId();
  return id ?? generated;
}

export function fieldDescription(id: string, hint?: string, error?: string, existing?: string) {
  return (
    [existing, hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(' ') || undefined
  );
}

export function Field({
  label,
  hint,
  error,
  children,
  required,
  fieldId,
  className,
  labelAsText = false,
}: FieldProps) {
  const labelContent = (
    <>
      {label}
      {required && (
        <span className="ds-required" aria-hidden="true">
          {' '}
          *
        </span>
      )}
    </>
  );
  return (
    <div className={classes('ds-field', className)}>
      {labelAsText ? (
        <span id={`${fieldId}-label`} className="ds-field-label">
          {labelContent}
        </span>
      ) : (
        <label className="ds-field-label" htmlFor={fieldId}>
          {labelContent}
        </label>
      )}
      {children}
      {hint && (
        <span id={`${fieldId}-hint`} className="ds-field-hint">
          {hint}
        </span>
      )}
      {error && (
        <span id={`${fieldId}-error`} className="ds-field-error">
          <Icon icon={TriangleAlert} size={13} /> {error}
        </span>
      )}
    </div>
  );
}

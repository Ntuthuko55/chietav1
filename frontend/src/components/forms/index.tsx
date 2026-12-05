import * as CheckboxPrimitive from '@radix-ui/react-checkbox';
import * as RadioPrimitive from '@radix-ui/react-radio-group';
import * as SelectPrimitive from '@radix-ui/react-select';
import * as SwitchPrimitive from '@radix-ui/react-switch';
import { Check, ChevronDown, ChevronUp, Minus, Search, X } from 'lucide-react';
import {
  forwardRef,
  type ComponentPropsWithoutRef,
  type InputHTMLAttributes,
  type TextareaHTMLAttributes,
} from 'react';
import { Icon } from '../../design/icons';
import { classes } from '../classes';
import { Button } from '../buttons';
import { Field, fieldDescription, useFieldId, type FieldDetails } from './Field';

export { PasswordInput } from './PasswordInput';

export interface InputProps extends InputHTMLAttributes<HTMLInputElement>, FieldDetails {
  fieldClassName?: string;
}

export const Input = forwardRef<HTMLInputElement, InputProps>(function Input(
  {
    id,
    label,
    hint,
    error,
    required,
    className,
    fieldClassName,
    'aria-describedby': describedBy,
    ...props
  },
  ref,
) {
  const fieldId = useFieldId(id);
  return (
    <Field {...{ label, hint, error, required, fieldId }} className={fieldClassName}>
      <input
        {...props}
        ref={ref}
        id={fieldId}
        className={classes('ds-input', className)}
        required={required}
        aria-invalid={error ? true : props['aria-invalid']}
        aria-describedby={fieldDescription(fieldId, hint, error, describedBy)}
      />
    </Field>
  );
});

export type TextareaProps = TextareaHTMLAttributes<HTMLTextAreaElement> & FieldDetails;

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaProps>(function Textarea(
  {
    id,
    label,
    hint,
    error,
    required,
    className,
    rows = 4,
    'aria-describedby': describedBy,
    ...props
  },
  ref,
) {
  const fieldId = useFieldId(id);
  return (
    <Field {...{ label, hint, error, required, fieldId }}>
      <textarea
        {...props}
        ref={ref}
        id={fieldId}
        className={classes('ds-input ds-textarea', className)}
        required={required}
        rows={rows}
        aria-invalid={error ? true : props['aria-invalid']}
        aria-describedby={fieldDescription(fieldId, hint, error, describedBy)}
      />
    </Field>
  );
});

interface SearchInputProps extends Omit<InputProps, 'type'> {
  onClear?: () => void;
  clearLabel?: string;
}

export const SearchInput = forwardRef<HTMLInputElement, SearchInputProps>(function SearchInput(
  {
    id,
    label,
    hint,
    error,
    required,
    className,
    fieldClassName,
    onClear,
    clearLabel = 'Clear search',
    'aria-describedby': describedBy,
    ...props
  },
  ref,
) {
  const fieldId = useFieldId(id);
  const showClear = !!onClear && !!props.value && !props.disabled && !props.readOnly;
  return (
    <Field {...{ label, hint, error, required, fieldId }} className={fieldClassName}>
      <div className="ds-search">
        <Icon icon={Search} className="ds-search-icon" />
        <input
          {...props}
          ref={ref}
          id={fieldId}
          className={classes('ds-input', className)}
          data-with-clear={showClear || undefined}
          type="search"
          required={required}
          aria-invalid={error ? true : props['aria-invalid']}
          aria-describedby={fieldDescription(fieldId, hint, error, describedBy)}
        />
        {showClear && (
          <Button
            className="ds-search-clear ds-icon-button"
            variant="ghost"
            size="small"
            onClick={onClear}
            aria-label={clearLabel}
          >
            <Icon icon={X} size={14} />
          </Button>
        )}
      </div>
    </Field>
  );
});

export interface SelectOption {
  value: string;
  label: string;
  disabled?: boolean;
  disabledReason?: string;
}

export interface SelectGroup {
  label: string;
  options: readonly SelectOption[];
}

export interface SelectProps
  extends ComponentPropsWithoutRef<typeof SelectPrimitive.Root>,
    FieldDetails {
  id?: string;
  options: readonly (SelectOption | SelectGroup)[];
  placeholder?: string;
}

export function Select({
  options,
  id,
  label,
  hint,
  error,
  required,
  className,
  placeholder = 'Choose an option',
  ...props
}: SelectProps) {
  const fieldId = useFieldId(id);
  return (
    <Field {...{ label, hint, error, required, fieldId }} className={className}>
      <SelectPrimitive.Root {...props} required={required}>
        <SelectPrimitive.Trigger
          className="ds-input ds-select-trigger"
          id={fieldId}
          aria-invalid={error ? true : undefined}
          aria-describedby={fieldDescription(fieldId, hint, error)}
        >
          <SelectPrimitive.Value placeholder={placeholder} />
          <SelectPrimitive.Icon>
            <Icon icon={ChevronDown} />
          </SelectPrimitive.Icon>
        </SelectPrimitive.Trigger>
        <SelectPrimitive.Portal>
          <SelectPrimitive.Content
            position="popper"
            sideOffset={6}
            align="start"
            className="ds-popup ds-select-content"
          >
            <SelectPrimitive.ScrollUpButton className="ds-select-scroll">
              <Icon icon={ChevronUp} />
            </SelectPrimitive.ScrollUpButton>
            <SelectPrimitive.Viewport className="ds-select-viewport">
              {options.map((option) =>
                'options' in option ? (
                  <SelectPrimitive.Group key={option.label}>
                    <SelectPrimitive.Label className="ds-menu-label">
                      {option.label}
                    </SelectPrimitive.Label>
                    {option.options.map((entry) => (
                      <SelectEntry key={entry.value} {...entry} />
                    ))}
                  </SelectPrimitive.Group>
                ) : (
                  <SelectEntry key={option.value} {...option} />
                ),
              )}
            </SelectPrimitive.Viewport>
            <SelectPrimitive.ScrollDownButton className="ds-select-scroll">
              <Icon icon={ChevronDown} />
            </SelectPrimitive.ScrollDownButton>
          </SelectPrimitive.Content>
        </SelectPrimitive.Portal>
      </SelectPrimitive.Root>
    </Field>
  );
}

function SelectEntry({ value, label, disabled, disabledReason }: SelectOption) {
  return (
    <SelectPrimitive.Item
      value={value}
      disabled={disabled}
      className="ds-menu-option"
      title={disabledReason}
    >
      <SelectPrimitive.ItemText>{label}</SelectPrimitive.ItemText>
      <SelectPrimitive.ItemIndicator className="ds-select-indicator">
        <Icon icon={Check} />
      </SelectPrimitive.ItemIndicator>
    </SelectPrimitive.Item>
  );
}

interface CheckboxProps extends ComponentPropsWithoutRef<typeof CheckboxPrimitive.Root> {
  label: string;
  error?: string;
}

export function Checkbox({
  id,
  label,
  error,
  className,
  'aria-describedby': describedBy,
  ...props
}: CheckboxProps) {
  const fieldId = useFieldId(id);
  return (
    <div className={classes('ds-choice-field', className)}>
      <div className="ds-choice">
        <CheckboxPrimitive.Root
          {...props}
          id={fieldId}
          className="ds-checkbox"
          aria-invalid={error ? true : props['aria-invalid']}
          aria-describedby={fieldDescription(fieldId, undefined, error, describedBy)}
        >
          <CheckboxPrimitive.Indicator className="ds-checkbox-check">
            <Icon icon={Check} size={13} />
          </CheckboxPrimitive.Indicator>
          <CheckboxPrimitive.Indicator className="ds-checkbox-mixed">
            <Icon icon={Minus} size={13} />
          </CheckboxPrimitive.Indicator>
        </CheckboxPrimitive.Root>
        <label htmlFor={fieldId}>{label}</label>
      </div>
      {error && (
        <span id={`${fieldId}-error`} className="ds-field-error">
          {error}
        </span>
      )}
    </div>
  );
}

interface RadioGroupProps
  extends ComponentPropsWithoutRef<typeof RadioPrimitive.Root>,
    FieldDetails {
  options: readonly SelectOption[];
}

export function RadioGroup({
  id,
  label,
  hint,
  error,
  options,
  required,
  className,
  ...props
}: RadioGroupProps) {
  const fieldId = useFieldId(id);
  return (
    <Field {...{ label, hint, error, required, fieldId, className }} labelAsText>
      <RadioPrimitive.Root
        {...props}
        className="ds-radio-group"
        required={required}
        aria-labelledby={`${fieldId}-label`}
        aria-invalid={error ? true : props['aria-invalid']}
        aria-describedby={fieldDescription(fieldId, hint, error, props['aria-describedby'])}
      >
        {options.map(({ value, label, disabled, disabledReason }, index) => (
          <div className="ds-choice" key={value}>
            <RadioPrimitive.Item
              className="ds-radio"
              value={value}
              id={`${fieldId}-${index}`}
              disabled={disabled}
              title={disabledReason}
            >
              <RadioPrimitive.Indicator className="ds-radio-indicator" />
            </RadioPrimitive.Item>
            <label htmlFor={`${fieldId}-${index}`}>{label}</label>
          </div>
        ))}
      </RadioPrimitive.Root>
    </Field>
  );
}

interface SwitchProps extends ComponentPropsWithoutRef<typeof SwitchPrimitive.Root> {
  label: string;
}

export function Switch({ id, label, className, ...props }: SwitchProps) {
  const fieldId = useFieldId(id);
  return (
    <div className={classes('ds-choice', className)}>
      <SwitchPrimitive.Root {...props} id={fieldId} className="ds-switch">
        <SwitchPrimitive.Thumb className="ds-switch-thumb" />
      </SwitchPrimitive.Root>
      <label htmlFor={fieldId}>{label}</label>
    </div>
  );
}

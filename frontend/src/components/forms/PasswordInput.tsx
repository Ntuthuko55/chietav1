import { Eye, EyeOff } from 'lucide-react';
import { forwardRef, useState } from 'react';
import { Icon } from '../../design/icons';
import { classes } from '../classes';
import { Field, fieldDescription, useFieldId } from './Field';
import type { InputProps } from './index';

export const PasswordInput = forwardRef<HTMLInputElement, Omit<InputProps, 'type'>>(
  function PasswordInput(
    {
      id,
      label,
      hint,
      error,
      required,
      disabled,
      className,
      fieldClassName,
      'aria-describedby': describedBy,
      ...props
    },
    ref,
  ) {
    const fieldId = useFieldId(id);
    const [visible, setVisible] = useState(false);
    const action = visible ? 'Hide password' : 'Show password';
    return (
      <Field {...{ label, hint, error, required, fieldId }} className={fieldClassName}>
        <div className="ds-password">
          <input
            {...props}
            ref={ref}
            id={fieldId}
            type={visible ? 'text' : 'password'}
            className={classes('ds-input', className)}
            required={required}
            disabled={disabled}
            aria-invalid={error ? true : props['aria-invalid']}
            aria-describedby={fieldDescription(fieldId, hint, error, describedBy)}
          />
          <button
            type="button"
            className="ds-password-toggle"
            aria-label={action}
            aria-controls={fieldId}
            title={action}
            disabled={disabled}
            onClick={() => setVisible((value) => !value)}
          >
            <Icon icon={visible ? EyeOff : Eye} size={20} />
          </button>
        </div>
      </Field>
    );
  },
);

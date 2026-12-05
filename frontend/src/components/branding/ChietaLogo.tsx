import { classes } from '../classes';
import './branding.css';

interface ChietaLogoProps {
  className?: string;
  decorative?: boolean;
  sidebar?: boolean;
}

/** Original CHIETA artwork, with the official small icon for the tablet sidebar. */
export function ChietaLogo({ className, decorative = false, sidebar = false }: ChietaLogoProps) {
  const base = import.meta.env.BASE_URL;
  return (
    <picture className={classes('chieta-logo', sidebar && 'chieta-logo--sidebar', className)}>
      {sidebar && (
        <source
          media="(min-width: 768px) and (max-width: 1023px)"
          srcSet={`${base}branding/chieta-favicon.png`}
          width={32}
          height={32}
        />
      )}
      <img
        src={`${base}branding/chieta-logo.png`}
        width={947}
        height={500}
        alt={decorative ? '' : 'CHIETA'}
        decoding="async"
      />
    </picture>
  );
}

import type { LucideIcon } from 'lucide-react';

interface IconProps {
  icon: LucideIcon;
  size?: number;
  className?: string;
}

/** Text-bearing parents give decorative icons their accessible meaning. */
export function Icon({ icon: Glyph, size = 16, className }: IconProps) {
  return (
    <Glyph
      size={size}
      strokeWidth={1.8}
      className={className}
      aria-hidden="true"
      focusable="false"
    />
  );
}

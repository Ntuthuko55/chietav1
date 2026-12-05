import { CircleAlert, CircleCheck, Info, TriangleAlert } from 'lucide-react';

export const feedbackIcons = {
  info: Info,
  success: CircleCheck,
  warning: TriangleAlert,
  error: CircleAlert,
} as const;

export type FeedbackVariant = keyof typeof feedbackIcons;

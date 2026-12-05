# Design system

Run Storybook at [http://localhost:6006](http://localhost:6006). The Foundations section shows the brand colours, typography, spacing, elevation, iconography and themes. Component documentation and examples use synthetic values. The preview toolbar switches between system, light, dark and high-contrast themes and provides desktop, tablet and phone viewports.

## Use the foundations

### Official logo

`ChietaLogo` in `frontend/src/components/branding` supplies the original CHIETA artwork to the identity screens and application shell. Assets are served locally from `frontend/public/branding`, retain their original aspect ratios and colours, and use a white backing across themes. The compact tablet sidebar uses CHIETA's own 32 px browser icon; the browser tab uses the same icon. Keep the Data Lab label separate from the artwork.

Sources retrieved from the [official CHIETA website](https://chieta.org.za/) on 3 December 2026:

- [Logo PNG](https://chieta.org.za/wp-content/uploads/2021/07/logo_simple.png), 947 by 500 pixels; SHA-256 `31a0aa60ee8cd0984e27f098a82273b4f36da6385230960d445b28eb41eec06d`.
- [Browser icon PNG](https://chieta.org.za/wp-content/uploads/2023/02/favicon-32x32-1.png), 32 by 32 pixels; SHA-256 `dc327e42451d527446e46e39aa0e2d657ee6b171cc2099e417ba602bcee1fe5b`.

The logo and trademark belong to CHIETA; they are not covered by the application's source-code licence.

### Interface tokens

- Use the semantic action, surface, border, text, focus and feedback tokens from `frontend/src/design/tokens.css`. Reserve the named source colours for foundations, charts and brand marks.
- Use Inter for interface text and tabular numerals for quantitative values. Use the monospaced typography token for code. Put user-facing strings in the `en-ZA` locale resources and use the shared Intl helpers for numbers and dates.
- Use the form-radius and overlay-radius tokens and the shared spacing scale. Cards use a flat bordered treatment. Overlay elevation distinguishes menus, sheets and dialogs from the underlying surface.
- At phone widths, stack content and use the mobile sheet layout for suitable overlays. Use the shared grid and keep DOM order consistent with the visual order.

| Breakpoint   | Width          | Grid                                  |
| ------------ | -------------- | ------------------------------------- |
| Mobile       | Up to 480 px   | 4 columns                             |
| Large mobile | 481–767 px     | 4 columns                             |
| Tablet       | 768–1023 px    | 8 columns                             |
| Laptop       | 1024–1279 px   | 12 columns                            |
| Desktop      | 1280–1599 px   | 12 columns                            |
| Wide desktop | 1600 px and up | 12 columns with a 1440 px content cap |

## Component inventory

Storybook includes 33 component pages and seven layout templates.

| Group             | Reusable components                                                |
| ----------------- | ------------------------------------------------------------------ |
| Buttons           | Button, IconButton                                                 |
| Forms             | Input, Textarea, Select, Checkbox, RadioGroup, Switch, SearchInput |
| Overlays          | DropdownMenu, Dialog, Sheet, Tooltip                               |
| Navigation        | Tabs, Stepper                                                      |
| Data display      | Card, DataTable                                                    |
| CHIETA components | KpiTile, RobotStatus, AnalyticalFlag, SensitivityBadge             |
| Feedback          | Alert, Toast, Skeleton, EmptyState                                 |

The library also documents Badge, Breadcrumb, ErrorState, Pagination, ProgressBar, Separator, Spinner and ThemeSwitcher.

Robot statuses are **Achieved**, **Below target**, **Nil achievement** and **Future target**. Analytical flags are **Ahead**, **Annual met**, **Data review required** and **Not assessed**. Sensitivity badges display **Public**, **Internal**, **Restricted** and **Highly restricted**. Pass the applicable classification to the component from application logic. Future permission checks belong on the server.

## Layouts

| Template              | Composition                                   |
| --------------------- | --------------------------------------------- |
| T1 Dashboard          | Summary tiles above detail panels             |
| T2 List and catalogue | Header, filters and list or table             |
| T3 Detail with tabs   | Record heading, tab navigation and content    |
| T4 Wizard             | Progress, current step and persistent actions |
| T5 Three-pane editor  | Tools, main editor and detail pane            |
| T6 Split workspace    | Primary content and companion pane            |
| T7 Focus              | A single task, preview or presentation        |

## Accessibility

The specification uses WCAG 2.1 AA as the baseline. Keep the skip link first in the tab order, make focus visible, associate labels and messages with their fields and use icons with plain-text status labels. Test menu, dialog, sheet and tab behaviour with keyboard navigation. Check focus entry, Escape and return to the trigger as applicable.

Use visible status and loading text with appropriate announcement semantics. Show tooltip content on focus as well as hover. Respect system and saved reduced-motion preferences. Check text and control contrast across the theme options, and test reflow and zoom before adding new component stories. See the [testing guide](../testing/README.md) for a short manual walkthrough.

# LibreListen design system

LibreListen uses Material 3 Expressive tonal surfaces, emphasized type, and varied corner shapes. A dusty-rose primary anchors navigation and playback. Sage identifies local narration and verified availability. The reader uses neutral paper, generous type, and restrained movement. [Material 3](https://m3.material.io/) · [Expressive typography](https://m3.material.io/styles/typography/overview/) · [Motion guidance](https://m3.material.io/styles/motion/overview/how-it-works)

## Color tokens

Use primitive values through semantic roles. Components bind their style properties to these roles. The browser preview maps roles in [theme.css](mockups/theme.css). Mirror those names in a QML theme singleton and emit scoped CSS variables for the chapter page.

| Role | Light | Dark | Typical use |
| --- | --- | --- | --- |
| Primary | #915568 | #E6AFC1 | Filled action, progress, focus |
| On primary | #FFFFFF | #492432 | Filled control text and icons |
| Primary container | #F2D5DC | #573540 | Resume panel and selected destination |
| On primary container | #55333F | #F2D5DC | Content and icons on the rose panel |
| Secondary | #735B64 | #D5B9C3 | Mauve accent |
| On secondary | #FFFFFF | #402B34 | Foreground on secondary |
| Secondary container | #EFDFE5 | #504049 | Selected segment, filter, or switch group |
| On secondary container | #3C2931 | #EFDFE5 | Selected segment and filter content |
| Tertiary | #5D6B57 | #BBCDB0 | Sage accent and local voice action |
| On tertiary | #FFFFFF | #293725 | Foreground on tertiary |
| Tertiary container | #DFE8D6 | #414E3B | Local model panel and success state |
| On tertiary container | #273522 | #DFE8D6 | Local model and success content |
| Background / surface | #FFF8F7 | #1B1417 | Window and dialog background |
| Surface container low | #FAF0F1 | #231B1F | Rail, shelves, settings rows |
| Surface container | #F5EAEC | #292125 | Secondary tonal container |
| Surface container high | #EFE3E6 | #342B30 | Tertiary action and hover layer |
| Surface container highest | #E9DDE0 | #40363B | Emphasized neutral state and track |
| Surface variant | #F0E1E5 | #3F3037 | Alternate background |
| On surface | #251C20 | #F0DFE4 | Main UI text |
| On surface variant | #55434A | #D5B9C3 | Supporting text and icons |
| Outline | #85737B | #A58D96 | Required control borders |
| Outline variant | #D8C2CA | #57454D | Supplementary separators |
| Error | #B3261E | #FFB4AB | Inline error on base surface |
| Reader paper | #FDFBF8 | #1E1C1B | Neutral reading canvas |
| Reader ink / muted | #2C2524 / #594D4B | #F4E8E3 / #CBBAB4 | Body text and chapter metadata |
| Reader selection mark | #915568 | #E6AFC1 | Underline and focus ring in chapter content |

Sepia reading uses #F5EBD7 paper, #362A25 ink, #624F42 secondary ink, and #765161 selection and focus. Keep the outer app theme independent of sepia. The default highlight overlays rose at 22% on light and sepia paper and 21% on dark paper. Sage and amber are alternatives. The color fill is reinforced by an underline for sentence and paragraph or an outline for the active word. High contrast strengthens edges and focus without changing the paper tint.

Only foreground/background roles specified in this system are interchangeable. Keep primary text actions on the base or low surface and session metadata on its tonal pair. The accompanying [contrast check](mockups/check_contrast.py) calculates WCAG relative luminance for semantic pairs, hover blends, and composited reading highlights. The check passed 80 text pairings and 50 control and focus pairings. The lowest ratios were 4.54:1 for text and 3.26:1 for an active word outline. The respective thresholds are 4.5:1 and 3:1. Decorative dividers and disabled controls have separate roles. Imported illustration covers carry book title and author in accessible text outside the artwork. [WCAG 2.2 contrast minimum](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) · [Non-text contrast](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html)

## Type and layout

Use Roboto for application labels with system fallbacks. Georgia or Noto Serif gives editorial titles their shape. Default chapter text uses Noto Serif or Georgia. Provide a system sans option, a wider-spaced sans preset, and installed-font selection. All sizes are logical pixels. Allow line height and controls to grow when scaled.

| Role | Size / leading | Weight | Where used |
| --- | --- | --- | --- |
| Display | 52–62 / 1.12 | 700–720 | Home and primary page titles |
| Editorial featured | 32–46 / 1.08 | 500 | Featured book name |
| Section | 26 / 1.12 | 650–670 | Dashboard sections and detail panels |
| Heading | 18 / 1.24 | 650–700 | Cards, narrator names, and settings |
| Body | 15 / 1.5 | 400 | Window copy |
| Action | 14–15 / 1.25 | 600–650 | Buttons, navigation, filters |
| Metadata | 12–13 / 1.4 | 400–650 | Author, duration, chapter labels |
| Chapter title | 42–67 / 1.02 | 500 | Title on neutral paper |
| Chapter body | 20 / 1.85 default | 400 default | Range 14–34 px, 1.30–2.20 line height, 400–600 weight, 0–0.12 em spacing |

Use a 4 px base grid and step sizes 4, 8, 12, 16, 24, 32, 40, and 48. Desktop gutters adapt from 26 to 52. The 224 px rail collapses to icons below 1080 logical pixels, with accessible names and tooltips in QML. The usual content width is around 1,150 px at a 1,440 px window. Keep large screens readable with a maximum shell width of 1,680 for the content column. The reader's independent chapter panel starts at 248 px; it collapses through a named toggle and in Focus mode. Chapter measure defaults to 680 px, adjustable from 420 to 860 and constrained by the viewport. Minimum supported layout check is 1024×768 logical; focus and reading remain reachable at fractional scaling or with side panels closed.

## Reusable components

| Component | Anatomy and sizing | Variants, behavior, and accessibility |
| --- | --- | --- |
| Navigation rail | 38 px brand tile, 48 px destination, 21 px icon and text | A selected destination uses tonal fill and weight. Tab moves through destinations, Enter opens, selected item exposes current-page state. Collapsed icons retain names. |
| Actions | 44 px minimum height, 16–18 px inline padding, pill radius | Filled, outlined, tonal, and text. Leading image is decorative alongside a label. Icon-only uses a 44 px target, accessible name and tooltip. A busy action keeps its width, reports state, and prevents duplicate submission. |
| Toggle, segment, and filter | 44 px target, labeled segment group, 2 px group gap | Selected uses a state fill and programmatic pressed or checked state. Switch also moves its thumb. Restore focus when a control redraws. |
| Cover and details | Cover, title, author, format, progress; 12 px cover corner, 20 px tile corner | Grid crops artwork without hiding titles; list uses smaller art and metadata columns. Missing art gets a format tile. Keyboard can open details, then reader. |
| Resume and voice feature | Asymmetrical 34/12 px corner shapes, artwork or narrator mark, progress or local status, one action | Resume is the strongest Home action. Sage means local/success only when supported by text and icon. Empty Home uses the same hierarchy with import as its action. |
| Chapter panel | 248 px baseline, 44 px rows, current chapter and progress | Moves into a collapsible panel for narrower layouts. Selected chapter is indicated by shape, weight and accessibility state. The reading pane follows it in tab and read order. |
| Playback tray | Current chapter and state, central transport, seek range and speed/voice/sleep/volume | 48×59 px primary control. Standard states include Ready, Generating, Buffering, Playing, Paused, Error. Keep controls in place as the label changes. Range value has spoken time, arrows adjust, and unavailable seeks provide a reason. |
| Text highlight | Semantic spans, neutral paper, app CSS variables | Sentence or paragraph surface with edge, word mark with border, combined or off. Word options require verified cues. Manual reading can suspend scroll following with a visible recovery action. |
| Settings row and search | Labeled text/input, supporting copy, logical grouping, 44 px minimum controls | Labels remain visible or programmatically named. Inputs keep clear boundaries and focus. Inline errors explain how to proceed. Main windows retain scroll position on ordinary adjustments. |
| Dialog and feedback | 26 px radius, up to 535 px wide, heading, body, ordered actions | Focus starts at the first relevant control or dialog title, Escape closes when safe, closing restores focus. Confirm model removal, remote text transmission, and library removal in context. Keep persistent errors visible and announce completed tasks politely. |

Use 3 px focus rings with 3 px offset and a light/dark inverse role on opposing tonal fills when needed. Pair selection and status color with shape, content, or a programmatic state. Hover state uses a tonal step or a subtle blend, and press should provide a quick response with no layout shift. Deep elevation belongs to dialogs and artwork only. Keep hover and selected changes around 160 ms. Use up to 240 ms for chapter-panel movement or scene transitions in QML. Reduced motion makes transitions instant and removes decorative spring and celebration animations. Reading follow uses immediate repositioning in reduced motion.

## Screen and flow references

- **Home:** reading progress and resume beside current narrator, with recently opened covers below.
- **Library:** search, format and status, collection, sort, grid/list, and linked book detail.
- **Reader:** collapsible TOC, quiet chapter view, active passage, mode switcher and transport.
- **Voice Studio:** local model beside optional custom endpoints, followed by a shorter voice list.
- **Settings:** persistent category navigation, scannable rows, and visible visual presets.
- **First launch:** welcome, optional Kokoro, then import. The third step allows users to continue with an empty library.

[Review the light and dark desktop screens and onboarding flow](mockups/README.md)

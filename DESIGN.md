---
name: PSM Safety Twin
description: Light engineering analysis workstation for inspecting documented safety evidence.
colors:
  ground: "#f1f2f3"
  surface: "#ffffff"
  raised: "#f7f8f9"
  border: "#dce0e3"
  rule: "#edf0f2"
  control: "#adb5bd"
  text: "#20262b"
  muted: "#57616a"
  accent: "#245fa6"
  amber: "#8a5b12"
  active: "#e2e6e9"
  primary-button: "#28323b"
  primary-button-hover: "#404d57"
  button-hover: "#e9edf0"
  button-active: "#dce1e5"
  canvas: "#fafbfc"
  warning-background: "#fffaf0"
  warning-border: "#e4d6b8"
  warning-text: "#785315"
  graph-neutral: "#64747b"
  graph-secondary: "#97a1a5"
  graph-amber: "#b17a29"
  graph-safeguard: "#367454"
  graph-edge: "#bac5c9"
  graph-focused: "#184579"
  graph-selected: "#121a20"
  row-selected: "#e5eef7"
  row-hover: "#f0f4f7"
typography:
  headline:
    fontFamily: '"IBM Plex Sans", "Segoe UI", sans-serif'
    fontSize: "22px"
    fontWeight: 600
    lineHeight: 1.25
    letterSpacing: "-0.25px"
  title:
    fontFamily: '"IBM Plex Sans", "Segoe UI", sans-serif'
    fontSize: "14px"
    fontWeight: 600
    lineHeight: 1.45
  body:
    fontFamily: '"IBM Plex Sans", "Segoe UI", sans-serif'
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.45
  data:
    fontFamily: '"IBM Plex Sans", "Segoe UI", sans-serif'
    fontSize: "13px"
    fontWeight: 400
  label:
    fontFamily: '"IBM Plex Sans", "Segoe UI", sans-serif'
    fontSize: "12px"
    fontWeight: 500
  metric:
    fontFamily: '"IBM Plex Sans", "Segoe UI", sans-serif'
    fontSize: "24px"
    fontWeight: 400
    lineHeight: 1.15
rounded:
  control: "2px"
spacing:
  compact: "4px"
  small: "8px"
  gap: "12px"
  panel-inline: "14px"
  medium: "16px"
  page: "20px"
components:
  button-primary:
    backgroundColor: "{colors.primary-button}"
    textColor: "{colors.surface}"
    typography: "{typography.label}"
    rounded: "{rounded.control}"
    padding: "6px 12px"
  button-primary-hover:
    backgroundColor: "{colors.primary-button-hover}"
    textColor: "{colors.surface}"
  button-secondary:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    rounded: "{rounded.control}"
    padding: "6px 12px"
  panel:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    rounded: "{rounded.control}"
  input:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    rounded: "{rounded.control}"
    padding: "6px 9px"
  navigation-active:
    backgroundColor: "{colors.active}"
    textColor: "{colors.text}"
    rounded: "{rounded.control}"
    padding: "7px 10px"
  notice-warning:
    backgroundColor: "{colors.warning-background}"
    textColor: "{colors.warning-text}"
    rounded: "{rounded.control}"
    padding: "10px 12px"
---

# Design System: PSM Safety Twin

## Overview

**Creative North Star: "Engineering analysis workstation"**

The interface supports close examination of registers, graph connections and their source evidence. Compact controls sit above a graph canvas, with a property inspector alongside it. A neutral light shell and restrained typography keep dense records readable.

This is a scan of the implemented system in `dashboard/assets/style.css`, `dashboard/app.py` and the graph category mapping in `dashboard/services.py`. The frontmatter is normative for shared primitives; the sidecar records responsive behavior and component details that the token schema cannot express.

References are the third-party IBM visual analysis from VoltAgent's Awesome DESIGN.md collection and Design Taste's Achromatic ledger direction (seed 391963962). These are inspiration, not an official IBM implementation. The chosen direction adapts the ledger's restrained structure to the user's labelled sidebar instead of an icon rail. No reference assets or trademarks are copied.

**Key Characteristics:**

- Labelled navigation and compact, aligned toolbars.
- Flat white work surfaces within a light gray shell.
- Blue for graph/data interaction; amber for unresolved findings.
- Dark primary actions, small corners and tabular numerical values.

## Colors

### Primary

The accent is a muted engineering blue. It connects links, focus outlines, coverage bars and key graph/data marks. The primary action uses dark charcoal, the implemented near-black button token.

**The Evidence Color Rule.** Use amber text for unresolved register findings. Graph amber also identifies deviation, cause and consequence categories; that categorical use does not itself indicate an unresolved match.

### Secondary

Graph safeguard green and the two graph grays distinguish entity types. Keep the existing category mapping: blue for Node and Alarm; neutral gray for Equipment and Instrument; lighter gray for Drawing and Loop; amber for Deviation, Cause and Consequence; green for Safeguard.

### Neutral

Ground provides the shell, surface provides panels and registers, and canvas provides the graph background and subtle informational surfaces. Border separates panels; rule separates internal rows. Muted text supports labels and explanations. Selected navigation uses the neutral active fill; selected table rows use the blue-tinted row fill. Warning notices combine the warning background, border and text tokens.

## Typography

IBM Plex Sans is self-hosted through `/assets/ibm-plex-sans.ttf` with a declared weight range of 100â€“700 and `font-display: swap`. Segoe UI and sans-serif are fallbacks. Use the single family for headings, controls, data and graph labels; SQL input retains its existing monospace treatment.

Page titles use the headline role, panel headings use title, and general prose uses body. Register cells and descriptions use data, compact captions and field labels use label, and metric values use metric. The graph's default labels are smaller (11px); focused and selected labels enlarge (18px). Entity inspector titles use 18px. Preserve tabular numerals on identifiers, metrics and register cells. Labels use sentence case rather than decorative tracking.

## Layout

Desktop has a fixed labelled navigation column (204px), a slim frame header (40px) and a content inset (20px). Pages center within a maximum width (1900px). The seven destinations remain Overview, Graph explorer, Reconciliation, Analytics, Trace connections, Copilot and Data explorer.

Shared gaps use the gap token. Overview content pairs a flexible canvas with a side column (300px). Graph analysis pairs a flexible canvas with an inspector (290px). Standard toolbars have four columns; the graph toolbar uses five fit-for-purpose columns. Register rows and headers are both 36px. Buttons and inputs have a desktop minimum height (32px); these are minimums, not fixed heights.

At widths up to 1200px, navigation narrows (184px), content inset becomes 16px, graph inspector narrows (260px) and overview side column narrows (270px). The graph toolbar becomes three columns.

At widths up to 900px, navigation enters normal document flow across the top. Its native details disclosure remains collapsible and links wrap horizontally. Workspace metadata and the footer hide. Graph and inspector stack, general toolbars become two columns, and the header shrinks (34px).

At widths up to 650px, navigation links, navigation summary, buttons and field inputs gain minimum 44px targets. Overview, analytics and paired content stack; the metrics retain two columns. The trace toolbar stacks. Main graph height becomes 340px. Registers retain horizontal scrolling and their 36px row density; mobile target enlargement does not imply taller register rows.

## Elevation & Depth

The shell and panels are flat. No custom box shadows are defined in the shared stylesheet. Surface tones, thin borders, internal rules and selection fills provide separation. Keep graph selection visible through its stronger outline and expanded label, and table selection visible through its row fill.

## Shapes

Shared panels, buttons, fields, navigation highlights and notices use the control corner token. Borders are generally one pixel. All graph entities use circles, with equal width and height. Category is communicated by color and labels; node size is bounded by documented degree, with fixed sizes for drawings and consequences. Small circular status and legend marks are intentional exceptions to rectangular controls.

## Components

### Buttons

Primary actions are dark filled rectangles with white text and the primary-hover fill on hover. Secondary actions have white fill, a control-colored border and neutral hover/active fills. Shared buttons use compact padding and a short background transition (150ms). Disabled buttons use subdued gray fill/text and a waiting cursor. Keyboard focus is a blue outline (2px) offset from the control (3px).

### Cards / Containers

Panels have white fill, a thin border and no custom shadow. Header padding is 10px vertically and 14px horizontally, with a subtle bottom rule. Small-screen panel headers reduce horizontal padding to 12px. Metrics form one bordered strip with internal vertical dividers rather than separate floating cards.

### Inputs / Fields

Field labels sit above controls with a small separation (5px). Inputs use the control-colored border and shared corners; placeholders remain muted. Textareas resize vertically. Search, dropdown and graph filters preserve visible labels. Keep the existing dropdown keyboard behavior; the shared focus treatment applies a blue outline. The question and SQL textareas have taller minimum sizes suited to their content.

### Navigation

Each destination has an icon and a visible label. Desktop links have a minimum height (34px), a neutral hover fill and a heavier active label on the active fill. Tablet links increase to 36px before mobile targets increase to 44px. Preserve the details summary for collapsing navigation at narrow widths and the skip link to the workspace.

### Graph canvas and property inspector

The canvas uses a lightly tinted background and a caption/readout area. Edge lines and arrowheads remain muted. Focused nodes receive a thicker blue outline (3px); selected nodes receive a thicker dark outline (3px). Both enlarge labels. Preserve circular nodes, dragging, panning/zoom controls, the optional Live physics toggle and the source-evidence inspector. Live physics uses the continuous Cola layout; it is off by default. Inspector descriptions and connection lists scroll within their desktop limits; the description limit is removed on small screens.

### Registers and warnings

AG Grid uses white rows with subtle separators, blue selection fill and a gentle hover fill. Sorting, filtering, resizing, pagination and single-row selection remain available. Unresolved findings use amber text alongside their written status. Warning notices have the shared subtle amber surface and border; text carries the meaning.

## Do's and Don'ts

### Do:

- **Do** preserve compact controls, labelled navigation and the existing seven routes.
- **Do** keep graph selection, register selection and keyboard focus distinguishable.
- **Do** keep source evidence available from the analysis workflow.
- **Do** honor reduced motion: custom transitions are removed and graph layouts/rows do not animate.
- **Do** retain mobile target enlargement and wrapping navigation.

### Don't:

- **Don't** treat category color or visual proximity as proof of connectivity or causality.
- **Don't** substitute an icon-only rail for the chosen labelled navigation.
- **Don't** add decorative gradients, floating shadows or large marketing typography to this workstation.
- **Don't** describe the reference as an official IBM design or copy its identity assets.

### Interface copy

Use short noun headings and action labels. Omit page subtitles that restate the heading or describe the interface. Show counts and source fields directly. Keep interpretation limits in collapsed Interpretation disclosures; errors and required recovery steps stay visible. Avoid repeated study/read-only labels and generic introductory prompts.

### Graph readability

Readable is the default neighborhood layout: deterministic positions reserve 152px horizontally and 92px vertically for each circle and label. Overview uses a 3-column preview. Circles are capped at 36px, with a 42px focus. Labels use 16px source type with wrapping; drawing prefixes and identifiers occupy separate lines. Instrument display labels omit the internal INST: namespace; underlying identities and inspector values remain unchanged. Force-directed, hierarchical and circular layouts remain optional.

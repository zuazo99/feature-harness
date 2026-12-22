# Screen design template

Template of `docs/design/screens/<screen>.design.md`: the living design contract of one screen. One file per
screen, not per feature. Whoever decides the design (UX/UI; in a one-person project, the product owner) owns it
and approves it; the planner may draft it or propose rows; the implementer and the reviewers never edit it.

`design_trace.py` (skill `feature-design-review`) reads this file, so keep the headings, the table columns and
the frontmatter keys exactly as below. Column order may not change.

## IDs

- Screen: `SCREEN` in upper case (`HOME`, `PROFILE`).
- Element: `SCREEN.element` in lower snake case, semantic, never visual (`HOME.refresh`, not `HOME.green_button`).
  The same string is the Compose `testTag`, the name of the layer in Figma and the `resource-id` in a device dump.
- State: `SCREEN@state` (`HOME@empty`). In Figma, the name of the frame of that state.
- Question and decision: `SCREEN-Qn`, `SCREEN-Dn`, never renumbered.
- A repeated element (list rows, cards) has one ID shared by every instance; tests count the instances.
- Renaming an ID means renaming the tag, the tests and the design layer together: choose IDs to last.

## Template

```markdown
---
id: <SCREEN>
title: <Pantalla>
owner: <who decides the design>
status: draft | approved          # the implementer starts only on approved
revision: <n>                     # +1 on every approved change
design_source: stitch | figma | none
design_file: <figma file URL | none>
tags_object: <Screen>Tags          # Kotlin object with one const per element ID
code: <path of the screen's package>
screenshots: <folder of the screenshot references>
---
# <Pantalla>

Tests: cada ID de elemento es una constante de `<Screen>Tags` que usan la pantalla (en Compose, `Modifier.testTag`) y los tests (`onNodeWithTag`), con un test por estado que comprueba sus elementos. Este documento no nombra los tests: la matriz con el fichero y la línea de cada uno sale de `design_trace.py <SCREEN>` (skill `feature-design-review` del plugin `feature-harness`).

## 1. Propósito
One sentence: what the user decides or does here.

## 2. Flujos
| ID | Entra desde | Sale hacia | Disparador |
|---|---|---|---|

## 3. Estados
| ID | Cuándo | Qué se ve | Referencia de diseño | Captura | Estado |
|---|---|---|---|---|---|
<!-- Referencia de diseño: Stitch folder, or Figma node-id (12-345) of the frame. -->
<!-- Captura: base name of the screenshot references (`home_empty` → home_empty_*.png), or a cell that
     starts with "—" and says why there is none (a declared gap). -->
<!-- Estado: construido | previsto: <feature-id>. -->

## 4. Elementos
| ID | Elemento | Tipo | Contenido | Oblig. | Estados | Fuente | Estado |
|---|---|---|---|---|---|---|---|
<!-- Tipo: texto | campo | acción | acción principal | tarjeta | lista | indicador | aviso. -->
<!-- Fuente: spec <feature-id> S<n>, DESIGN.md, Stitch/Figma reference, or a decision SCREEN-Dn. -->

## 5. Textos
| Clave | Texto | Elemento |
|---|---|---|

## 6. Accesibilidad
Content descriptions, focus order, primary actions of 56 dp, colour pairs whose contrast must be checked.

## 7. Preguntas abiertas
| ID | Pregunta | Recomendación | Quién decide | Bloquea | Estado |
|---|---|---|---|---|---|
<!-- Bloquea: the feature that cannot be implemented until it is closed, or "—". -->

## 8. Decisiones
| ID | Fecha | Decisión | Quién | Feature | ¿DESIGN.md? |
|---|---|---|---|---|---|

## 9. Cambios
| Revisión | Fecha | Cambio | Feature |
|---|---|---|---|
```

## How the parts link

- A feature spec does not copy this table: its `Visual Design Impact` names the screen, the revision it builds on
  and its delta (`añade HOME.summary_card`, `cambia HOME@content`).
- An element the feature needs that is not in an approved revision is an open question for the design owner,
  never an invented row.
- The design-reviewer runs `design_trace.py <SCREEN> --feature <feature-id>`: rows `construido` and rows
  `previsto: <feature-id>` must be complete; rows planned for other features are listed, not checked.
- When the orchestrator accepts the feature, it turns its `previsto: <feature-id>` rows into `construido`, raises the
  revision and adds a row to `Cambios` (the only edit outside the design owner, and only of those cells).
- Durable decisions that apply to more than one screen go up to `DESIGN.md` (column `¿DESIGN.md?`).

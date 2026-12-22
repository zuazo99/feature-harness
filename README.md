# feature-harness

Plugin de Claude Code con un harness agéntico para llevar un proyecto **feature a feature**:

- entrevista de producto;
- arranque del repo;
- cuatro papeles separados (planner, implementer, validator y design-reviewer);
- tu OK antes de dar una feature por aceptada;
- contratos de pantalla, comparación visual antes/después y una auditoría del propio harness.

La idea central es separar los papeles:
- quien implementa no se valida a sí mismo;
- el estado de cada feature vive en ficheros (`feature_list.json`, `PROGRESS.md`), no en la memoria del chat;
- unos hooks deterministas impiden que un papel haga el trabajo de otro.

Versión 0.1.0.

## Qué trae

| Bloque | Pieza | Qué hace |
|---|---|---|
| Arranque | `build-brief` | Entrevista de producto, una pregunta cada vez: brief, dominio, alcance y riesgos |
| | `harness-starter` | Crea el arranque del repo: `AGENTS.md`, `init.sh`, `PROGRESS.md` y `feature_list.json` |
| Flujo de features | `feature-flow` | Orquestador: lleva una feature por planner → implementer → validator (→ design-reviewer), con 3 vueltas de reparación como máximo. Te pide el OK antes de marcar `accepted` y de hacer el commit |
| | `feature-spec` + agente `planner` | Escribe la spec de una feature en `docs/specs/` |
| | `feature-implementer` + agente `implementer` | Implementa la spec, se verifica y deja la feature en `passing` |
| | `feature-validator` + agente `validator` | Revisión independiente: `accept`, `revise` (con dueño) o `block` |
| Diseño | `feature-design-review` + agente `design-reviewer` | Solo en features con `"visual": true`. Captura «después», compara con el «antes» (`compare_images.py`), comprueba toque y contraste (`design_checks.py`) y la traza del contrato de pantalla (`design_trace.py`) |
| | Plantilla de contrato de pantalla | `docs/design/screens/<pantalla>.design.md`: estados, elementos con ID (= `testTag` / `data-testid`), textos y preguntas. La plantilla está en `skills/feature-spec/references/` |
| Auditoría | `harness-audit` | Comprueba `feature_list.json` (ids, dependencias, ciclos, `visual`), los contratos de pantalla y, si el proyecto tiene `.claude/` propio, sus rutas, agentes y hooks |
| Hooks | `planner-write-scope` | El planner solo escribe `docs/specs/`, los contratos de pantalla y `feature_list.json` |
| | `reviewer-bash-scope` | Validator y design-reviewer no cambian git ni la evidencia de otros papeles |
| | `no-accepted-status` | Ningún subagente marca `accepted`: solo el orquestador, tras tu OK |
| | `no-captures-in-commit` | Ningún commit lleva capturas, volcados de UI ni volcados de datos |

Los tres primeros hooks solo actúan dentro de su subagente. La sesión principal no queda limitada.

## Requisitos

- Claude Code.
- `jq`: lo usan los hooks de shell. Sin él, bloquean todas las llamadas por seguridad.
- Python 3: lo usan los hooks y los scripts.
- Pillow, solo si vas a usar la comparación de capturas (`compare_images.py`).

En macOS:

```bash
brew install jq python
```

En Debian o Ubuntu:

```bash
sudo apt install jq python3
```

Pillow, si la necesitas:

```bash
python3 -m pip install Pillow
```

## Instalarlo

Desde GitHub, para todas las sesiones:

```bash
claude plugin marketplace add zuazo99/feature-harness
```

```bash
claude plugin install feature-harness@feature-harness
```

Se instala para tu usuario: vale para todos tus proyectos y **no hace falta ningún `settings.json` en cada repo**.

Para probar una copia local, solo en una sesión:

```bash
claude --plugin-dir ~/git/feature-harness
```

### Actualizaciones

En los marketplaces de terceros, como este, la actualización automática viene **desactivada**. Dos formas de recibir versiones nuevas:

- **Automática:** en Claude Code, `/plugin` → pestaña *Marketplaces* → `feature-harness` → activa la actualización automática. Desde entonces, al arrancar cada sesión, Claude Code mira el repo y actualiza el plugin. Una sesión que ya estaba abierta lo carga con `/reload-plugins`.
- **A mano**, cuando quieras:

  ```bash
  claude plugin marketplace update feature-harness
  ```

Si tienes `DISABLE_AUTOUPDATER=1` o `DISABLE_UPDATES=1`, la actualización automática no se hace. Para que se haga igualmente, añade `FORCE_AUTOUPDATE_PLUGINS=1`.

### Para todo un equipo en un repo (opcional)

Si un repo lo usa más gente, puedes dejarlo configurado en el `.claude/settings.json` del repo, versionado. Al abrir el proyecto y confiar en la carpeta, a cada persona se le ofrece el marketplace con el plugin y la actualización automática activada:

```json
{
  "extraKnownMarketplaces": {
    "feature-harness": {
      "source": { "source": "github", "repo": "zuazo99/feature-harness" },
      "autoUpdate": true
    }
  },
  "enabledPlugins": {
    "feature-harness@feature-harness": true
  }
}
```

Si el fichero ya existe, añade solo esas dos claves. También puedes instalarlo solo para un proyecto con `claude plugin install feature-harness@feature-harness --scope project`, que escribe ese mismo fichero.

## Empezar un proyecto

1. `/feature-harness:build-brief`: la entrevista de producto.
2. `/feature-harness:harness-starter`: crea `AGENTS.md`, `init.sh`, `PROGRESS.md` y `feature_list.json`. Cada feature lleva un `"visual"` booleano.
3. `./init.sh` tiene que pasar antes de la primera feature.
4. `/feature-harness:feature-flow`: coge la primera feature con sus dependencias en `accepted` y la lleva hasta tu OK.

## Las cuatro formas de llevar una feature

| Forma | Cómo |
|---|---|
| Todo seguido | `/feature-harness:feature-flow` (o con un id de feature) |
| Paso a paso | `/feature-harness:feature-flow`, pidiéndole «solo el siguiente paso» |
| Skills sueltas | `/feature-harness:feature-spec` → `/feature-harness:feature-implementer` → `/feature-harness:feature-validator` → `/feature-harness:feature-design-review`, cada una cuando quieras |
| Solo auditar | `/feature-harness:harness-audit` |

Todas las skills funcionan sin `feature-flow`. Dos diferencias si las usas sueltas:
- **Lo que hace el orquestador te toca a ti:** repartir los `revise`, marcar `accepted` y hacer el commit.
- **Los hooks de papel no actúan:** las skills corren en tu sesión y no dentro de un subagente. Para que el validator sea independiente, lánzalo en una sesión nueva (`/clear`).

## Qué pone el proyecto

El plugin trae el cómo. El qué es de cada proyecto, y las skills lo leen desde la raíz:

- `AGENTS.md` (o `CLAUDE.md`): comandos, método de captura visual y estándares por zona de código.
- `feature_list.json` y `PROGRESS.md`: el estado.
- `DESIGN.md`, `CONSTRAINTS.md`, `docs/adr/`: si existen.
- `docs/design/screens/`: los contratos de pantalla, si usas el bloque de diseño.

Para añadir a `init.sh` la traza de cada contrato, copia `design_trace.py` al proyecto o llama a la copia instalada del plugin.

Si un proyecto define su propio agente para un papel en `.claude/agents/` (por ejemplo `planner.md`), `feature-flow` usa ese en lugar del del plugin. Los hooks también lo reconocen.

Por defecto, las imágenes de un commit solo pueden ir en carpetas llamadas `screenshots`, `res`, `design`, `assets`, `public`, `static`, `images`, `img` o `docs`. Para fijar otras, define `HARNESS_IMAGE_DIRS="ruta1/,ruta2/"`.

## Qué no trae

- **Estándares de una plataforma**, como las reglas de arquitectura y testing de Android. Un plugin no puede traer `.claude/rules/` que se carguen solas por ruta, así que van en el propio proyecto.
- **El flujo entre modelos con Orca**, donde implementa otro modelo y Claude revisa.
- **Hooks de secretos de un proyecto concreto.**

## Comprobar el plugin

```bash
python3 -B -m unittest discover -s hooks/tests -q
```

```bash
python3 -B -m unittest discover -s skills/feature-design-review/scripts -q
```

```bash
python3 -B -m unittest discover -s skills/harness-audit/scripts -q
```

```bash
claude plugin validate .
```

## Estado

**Probado**
- Los tests de los scripts y los hooks.
- `claude plugin validate`.
- En una sesión real con `--plugin-dir`:
  - se cargan las 8 skills y los 4 agentes;
  - el planner arranca con `feature-spec` precargada;
  - dentro del planner, los hooks reciben `agent_type: "feature-harness:planner"`, y en la sesión principal no reciben ninguno.

**Sin probar todavía**
- Una feature completa con `feature-flow` en un proyecto nuevo.
- El bloque de diseño fuera de Android.
- La instalación desde el marketplace.

## Licencia

MIT (ver `LICENSE`).

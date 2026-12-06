# prompt-benchmark-cli

CLI offline en Python (0 dependencias externas) que audita, puntúa (`0–100`) y compara versiones de prompts para humanos y agentes de IA.

Keyword: `PROMPT`

## Qué evalúa (`audit`)

Analiza 6 dimensiones clave en español o inglés:
1. **Rol / Contexto** (`role_context`)
2. **Objetivo concreto** (`concrete_goal`)
3. **Formato de salida** (`output_format`)
4. **Restricciones / Límites** (`constraints_limits`)
5. **Ejemplos / Few-shot** (`examples_few_shot`)
6. **Regla anti-alucinación** (`anti_hallucination`)

Además detecta palabras vagas o ambiguas (p. ej. `mejorar`, `bueno`, `bonito`, `algo`, `cosas`, `etc.`), estima tokens y genera mejoras accionables.

## Instalación

Requiere Python 3.9+ (solo biblioteca estándar).

```bash
pip install -e .
```

O sin instalar, ejecutando desde `src`:

```bash
PYTHONPATH=src python -m pbench audit examples/prompt-malo.md
```

## Uso

### 1. Auditar un prompt (`audit`)

```bash
pbench audit examples/prompt-pro.md
```

Con salida JSON y umbral mínimo para CI/scripts (`--fail-below`):

```bash
pbench audit examples/prompt-malo.md --json --fail-below 70
```

Si `quality_score < fail-below`, imprime el reporte y termina con código de salida `2`.

### 2. Comparar dos versiones (`diff`)

```bash
pbench diff examples/prompt-malo.md examples/prompt-pro.md
```

Muestra el delta de score, delta de tokens estimados y las dimensiones ganadas o perdidas (también soporta `--json`).

## Tests

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

## Licencia

Apache License 2.0 — Copyright 2026 Andrés Valero. Ver [LICENSE](LICENSE).

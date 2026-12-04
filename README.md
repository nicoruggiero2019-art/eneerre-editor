# EDITOR ENEERRE

Editor semiautomático para videos de gameplay: convierte un crudo en una secuencia editable para Premiere (XML), con detección de momentos, cortes y apoyo de un modelo local (Ollama).

## Requisitos

- Python 3.12 (el instalador lo exige)
- [Ollama](https://ollama.com) con un modelo local (solo para la parte semántica; se usa solo `127.0.0.1`)
- Windows (los scripts de instalación son `.ps1` / `.cmd`)

## Instalación

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-lock.txt
```

## Uso

```powershell
.\INICIAR_EDITOR.cmd
```

Las guías de uso están en `GUIA_V2.md` y `GUIA_V3.md`. La arquitectura, en `docs/ARQUITECTURA.md`.

## Tests

```powershell
pytest
```

## Notas

- Los videos, modelos y resultados no están en el repo (ver `.gitignore`).
- Los proyectos personales de edición no forman parte de este repositorio.

## Licencia

MIT. Ver [LICENSE](LICENSE).

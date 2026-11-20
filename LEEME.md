# Edith — núcleo de autoevolución

## Cómo armar la carpeta en tu PC

```
edith\
  validador.py
  evolucion.py
  estado.json
  modulos\
    __init__.py      (archivo vacío)
    precios.py
  tests\
    __init__.py      (archivo vacío)
    test_precios.py
```

Los dos `__init__.py` van vacíos. Créalos con el Bloc de notas y guárdalos con ese nombre.

## Comandos (en la terminal, dentro de la carpeta edith)

| Comando | Qué hace |
|---|---|
| `python evolucion.py estado` | Revisa que estado.json cuadre |
| `python evolucion.py pruebas` | Corre las pruebas |
| `python evolucion.py mejorar modulos/precios.py "agrega una función para descuentos por mayoreo"` | Edith propone, prueba y te pide permiso |
| `python evolucion.py deshacer` | Regresa el último cambio |
| `python evolucion.py historial` | Ve cómo ha evolucionado |

Ollama tiene que estar abierto. Usa `qwen3.5:9b`. Para usar otro modelo:
`set EDITH_MODELO=llama3` antes del comando.

## Reglas que Edith no se puede saltar

1. Solo toca los archivos listados en `modulos_editables` de estado.json.
2. Nunca toca validador.py, evolucion.py ni tests\ (así no puede hacer trampa).
3. Prueba cada cambio en una copia antes de tocar el original.
4. Si falla una sola prueba, rechazado.
5. Sin tu "s", no se aplica nada.
6. Siempre guarda respaldo antes. `deshacer` lo regresa.

## Para que crezca hacia Jarvis

Cada módulo nuevo (agenda, ventas, taller…) se agrega así:
1. Crea `modulos\agenda.py`.
2. Crea `tests\test_agenda.py` con pruebas de lo que debe hacer.
3. Agrega `"modulos/agenda.py"` a `modulos_editables` en estado.json.

Las pruebas las escribes tú (o me las pides). Son lo que define qué es "mejor".

# Guía para una IA: Jarvis y la Oficina Nivara

Copia pública del código, tomada de la PC el 27 de diciembre de 2026. Sin claves, datos ni modelos.
**Es para leer, no corre sola:** la Oficina usa módulos de KING-AI (`config`, `core`, `business`, `tools`, `integrations`), que es privado. Jarvis usa la librería [mileen](https://github.com/angel-ttv/mileen). `proyectos.py` trae solo 2 de los 18 proyectos y `ventas_pos.py` no trae teléfono.

## Jarvis (`jarvis-pc/`, Flask, puerto 5000)

Orden al recibir un mensaje (`arranque.py`): 1) tiendas de KING, 2) informes, 3) control de PC, 4) herramientas de mileen, 5) el modelo. Los pasos 1 a 3 usan reglas fijas, no IA.

| Archivo | Qué hace |
|---|---|
| `arranque.py` | Prende Jarvis y modifica `mileen/voz_jarvis.py` en memoria |
| `rapido.py` | Contesta con `jarvis-fuerte` (Qwen3.5 2B) o `jarvis-rapido` (0.8B) por Ollama; si falla, con el modelo propio de 335M |
| `maestro.py` | gpt-oss:20b o qwen3.5:9b revisan respuestas y guardan lecciones |
| `entrenar/turno.py` | Pausa agentes y lecciones hasta 90 s después de platicar |
| `control_pc.py` | Programas, páginas, volumen, música, captura, bloquear, apagar con confirmación |
| `informes.py` | Lee las bases de KING en solo lectura; no lee el diario de la Oficina |
| `ventas_pos.py` | Lleva tiendas y pagos; prepara mensajes que manda Ángel |
| `oido.js` | Palabra «Jarvis» con el micrófono del navegador |
| `celular.py` | Entrada por Tailscale con contraseña |
| `escuela.py`, `entrenar/` | Lecciones, examen y medición de velocidad |

## Oficina (`oficina-nivara/`, puerto 8770)

| Archivo | Qué hace |
|---|---|
| `oficina/encargado.py` | Cada 10 s revisa y reinicia programas; sirve la página y la API |
| `oficina/diario.py` | SQLite con agentes y tareas; decide qué sigue |
| `oficina/agentes.py` | Hace una tarea a la vez con Qwen, la revisa y la corrige una vez |
| `oficina/proyectos.py` | Fichas, libretas y preguntas de investigación |
| `oficina/papeles.py` | Borradores legales |
| `oficina/edificio.html` | Edificio 3D con Three.js |

Estados: `pendiente`, `haciendo`, `revisar`, `hecho`, `atorada`, `descartada`. Primero va lo que anota Ángel; si no hay nada, se turnan investigar y mejorar. Las mejoras esperan aprobación. Las investigaciones se guardan solas si sus datos coinciden con las fuentes.

## Lo que falta

1. Que Jarvis hable por partes: `rapido.py` usa `stream: False` y espera la respuesta completa.
2. Que Jarvis lea el diario de la Oficina (solo lectura) y lo resuma.
3. Calendar, correo, WhatsApp y llamadas, en módulos separados. Hoy no existen.

## Reglas

- Jarvis y los agentes no mandan mensajes, no publican y no cobran. Ángel aprueba.
- Lo personal va separado del negocio.
- No usar respuestas de Claude, ChatGPT o Gemini para entrenar. Qwen, gpt-oss y DeepSeek sí.
- Propón un cambio a la vez, con respaldo y pruebas. No inventes lo que no esté aquí.

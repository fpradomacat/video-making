# video-making

Herramientas para producir videos de YouTube en español (canal de meditación,
respiración y charlas) sin editor de video: **audio → mp4 con fondo de marca →
miniatura**, todo desde la terminal.

Pensado para usarse con la estructura de carpetas de Fede en Windows
(`D:\Videos\03-VIDEO_MAKING`), pero los scripts encuentran sus recursos por
ubicación relativa, así que funcionan desde cualquier carpeta.

## Qué hace

| Script | Para qué |
|---|---|
| `scripts/video.py` | Todo en uno desde el `video.json` de la carpeta: genera la música (meditación), arma el mp4 y una miniatura por cada elemento de `miniaturas`. Ver `ejemplo-video.json`. |
| `scripts/crear_video.py` | Audio → mp4 (fondo con zoom lento, insignia "Voz: Fede" que aparece y desaparece) + miniatura. En modo charla corta silencios con auto-editor. |
| `scripts/fondo.py` | Genera el fondo 1920x1080 (título, subtítulo, marca "meditawork") a partir de fondos limpios. |
| `scripts/miniatura.py` | Miniatura PNG 1280x720 de charla o meditación: etiqueta, título de 1–2 líneas, subtítulo, logo y, en charla, foto en círculo. |
| `music/meditacion_loop.py` | Generador parametrizable de música de fondo para meditaciones. |

Los `.bat` de la raíz (`crear_video.bat`, `miniatura.bat`) son lanzadores.

## Uso rápido

En la carpeta del proyecto, con `audio.wav` (voz a -16 LUFS) y `video.json`:

```
video
```

A mano, sin `video.json`:

```
crear_video audio.mp3 --modo meditacion --titulo "Sentir sin cambiar nada" --palabra "CALMA"
crear_video audio.mp3 --modo charla --titulo "Por qué nos cuesta soltar|el control" --subtitulo "Charla sobre incertidumbre" --palabra "Soltar el control"
```

- **meditacion**: estilo noche, no corta silencios.
- **charla**: estilo día, corta silencios.

Miniatura sola (con subtítulo):

```
miniatura --tipo charla --titulo "Estados|alterados" --subtitulo "sin sustancias"
miniatura --tipo meditacion --titulo "Soltar" --subtitulo "antes de dormir" --salida listo/miniatura.jpg
```

`crear_video` también genera la miniatura (con `--palabra` como título, sin
subtítulo); `miniatura.py` sigue aceptando esa forma vieja (`fondo palabra --estilo`).
El título se escribe tal cual; si no entra en una línea se parte solo en 2
(o elegís el corte con `|`).

Documentación completa de opciones en [`LEEME.txt`](LEEME.txt).

## Requisitos

- Python 3 con `pillow` y `auto-editor` (`pip install pillow auto-editor`)
- `ffmpeg` y `ffprobe` en el PATH

## Estructura

```
scripts/    scripts de Python
fondos/     fondos limpios (sin texto) exportados de Canva
foto/       avatar circular para la insignia y avatar-actual.jpg para la miniatura de charla
fuentes/    Cardo, Aileron, Raleway, Quicksand, Poppins, Crimson Text
music/      música de fondo (los .wav no se suben a Git)
```

Las fuentes tienen licencia OFL (ver los `OFL.txt` incluidos).

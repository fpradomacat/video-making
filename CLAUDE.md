# Contexto para Claude

Proyecto de Fede (habla español rioplatense, voseo): caja de herramientas para
su canal de YouTube "meditawork" (meditación, breathwork, charlas). Responder
en español.

## Objetivo
Producir videos rápido y gratis: audio de Audacity → mp4 → miniatura, sin
Kdenlive ni Canva por video. El usuario solo cambia el título (y a veces el
subtítulo) en cada video.

## Estructura y convenciones
- Esta carpeta es la caja de herramientas; nada de un video concreto se guarda acá.
- Los proyectos viven en `D:\Videos\01-PROJECTS\AAAA_MM_DD-slug`. Dentro: nombres
  cortos por rol; el video final lleva el nombre de la carpeta (con fecha).
- Los scripts ubican recursos con `RAIZ` = carpeta padre de `scripts/`.
- Claude puede correr los scripts en la PC (Windows, ffmpeg y auto-editor instalados).
  Probar en una copia de la carpeta del proyecto (scratchpad), no en 01-PROJECTS.

## Pipeline principal (video.py + video.json)
- Flujo: el usuario graba, deja `audio.wav` (voz sola, ya a -16 LUFS) y `video.json`
  en la carpeta y corre `video.bat`. El JSON lo arma a partir de la ficha de Notion
  (base "Guiones YouTube"); el próximo paso es leer Notion directamente.
- `video.py` hace `chdir` a la carpeta, valida claves (error con sugerencia si hay
  typos), genera `musica.wav` con `music/meditacion_loop.py --sesion` (duración del
  audio + 1 s) y la cachea con `musica.json` (parámetros + segundos); llama a
  `crear_video.py --musica` y a `miniatura.py` por cada elemento de `miniaturas`
  (`listo/miniatura-N.jpg`; JPG para no pasar los 2 MB de YouTube).
- Música: meditación sí por defecto, charla no. Mezcla sin tocar niveles (amix
  normalize=0) + alimiter sin auto-level; fundido final de 8 s.

## Decisiones de diseño
- `crear_video.py`: `--modo meditacion|charla` obligatorio. Meditación: estilo
  noche, SIN cortar silencios (los controla en Audacity; `--con-cortes` lo fuerza).
  Charla: estilo día, auto-editor `--margin 0.3sec -tb 30 --edit audio:mincut=30`
  (solo silencios >= 1 s, `--corte-minimo`; con 0.2sec y sin mincut cortaba ~150
  respiraciones y el audio sonaba apurado y entrecortado); `--mantener DESDE-HASTA`
  auto-editor solo exporta la línea de tiempo (`--export v3`; en cada clip `offset` =
  posición en el original, `start` = en la salida) y `cortar_tramos()` corta con
  ffmpeg (asplit + atrim + concat, fundidos de 5 ms). El audio que renderiza
  auto-editor 29.0.5 salía corrupto (acelerado/saturado, sin correlación con el original).
  (repetible) conserva pausas largas vía `--add-in` (requiere unidades: `8s,14s`).
- `fondo.py`: dibuja título/subtítulo/marca con Pillow (supersampling x4, kerning
  y tracking por carácter) replicando posiciones de Canva. Títulos de 2 líneas con
  `|`; si es largo se parte y/o achica solo. `reparar_marca()` tapa una marca
  residual en `dia_limpio.png`.
- Tipografías: título Cardo; subtítulos Aileron (ambos estilos); marca "meditawork"
  en Raleway ("medita" Bold + "work" Regular); insignia Cardo.
- `miniatura.py`: diseño fijo con `--tipo charla|meditacion --titulo "L1|L2" --subtitulo`.
  Coordenadas en `DISENO` (y = línea base, Pillow anchor "ls"). Título Crimson Text Bold
  #FFF7E8, subtítulo Crimson Text SemiBold #FFCD82, sombra #00141E 170/255 4 px abajo
  blur 8. Título tal cual (sin mayúsculas forzadas); sin `|`, si no entra en 820 px
  prueba 2 líneas (corte más parejo) y elige lo que dé letra más grande; después achica. Etiqueta en píldora (Poppins Medium) y
  logo "medita" Poppins Bold + "work" Poppins Light. Charla: degradado #061C28 (110→0 al
  85% del ancho) + foto `avatar-actual.jpg` en círculo de 300 px con borde de 10 px
  incluido, recorte `RECORTE_FOTO` elegido a mano (la foto tiene fondo liso y la remera
  cortada en recto abajo/izquierda). Meditación con 2 líneas: 140 px, bases 265/390
  (no venía en el diseño). Acepta la forma vieja `fondo palabra --estilo` (la usa
  crear_video.py, sin subtítulo); las opciones viejas (incl. `--fuente`) se aceptan sin efecto. Poppins y
  Crimson Text vienen de google/fonts (OFL). Quicksand ya no se usa.
- Fondo animado con zoom lento + insignia con foto: para variar el contenido y
  no parecer imagen estática repetitiva (política de contenido inauténtico de YouTube).

## Gotchas de Windows
- Decodificar subprocess con `encoding="utf-8", errors="replace"` (cp1252 rompía).
- auto-editor con `--no-open` (si no abría Windows Media Player).
- Archivos entregados con saltos de línea CRLF. Notepad lee mal `.md`: la
  documentación para el usuario es `LEEME.txt`; `README.md` es para GitHub.
- Imprimir mensajes de progreso ANTES de operaciones largas.

## Git
- Remoto: https://github.com/fpradomacat/video-making.git
- `*.wav` está en `.gitignore` (GitHub rechaza archivos >100 MB).

## Al cambiar cosas
- Verificar contra los fondos y fuentes reales; no afirmar sin comprobar.
- Mantener `LEEME.txt` actualizado si cambian opciones.

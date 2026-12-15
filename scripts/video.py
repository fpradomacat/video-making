#!/usr/bin/env python3
"""
video.py - Arma el video completo de una carpeta de proyecto a partir de su video.json.

En la carpeta del proyecto (01-PROJECTS\\AAAA_MM_DD-slug) tiene que haber:
  audio.wav    la voz grabada y normalizada (-16 LUFS)
  video.json   los textos y opciones (ver ejemplo-video.json en la caja de herramientas)

Hace, en orden:
  0. Miniaturas primero (tardan segundos), una por elemento de "miniaturas":
     listo\\miniatura-1.jpg, -2, ... para mirarlas mientras se arma el resto.
  1. Música de fondo (meditación por defecto; charla no lleva salvo que la pidas) con
     music/meditacion_loop.py, de la duración del audio. Se guarda como musica.wav y
     solo se vuelve a generar si cambian sus parámetros o la duración.
  2. Fondo con título/subtítulo, video mp4 con la música mezclada (crear_video.py).

Uso (desde la carpeta del proyecto, o pasándola como argumento):
  video
  video D:\\Videos\\01-PROJECTS\\2026_12_14-meditacion-senti_respiracion
  video --solo-miniaturas        (rehace solo las miniaturas)
"""
import argparse
import difflib
import json
import math
import os
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent if AQUI.name.lower() == "scripts" else AQUI
GENERADOR = RAIZ / "music" / "meditacion_loop.py"

CLAVES = {"modo", "notion", "audio", "fondo", "miniaturas", "musica", "mantener", "video"}
CLAVES_FONDO = {"titulo", "subtitulo", "estilo", "fuente_subtitulo", "sombra"}
CLAVES_MINIATURA = {"titulo", "subtitulo", "fondo", "foto", "recorte"}
# Parámetros de meditacion_loop.py que se pueden poner en "musica" (mismos nombres que su CONFIG).
CLAVES_MUSICA = {"preset", "pad_tipo", "duracion", "tonalidad", "volumen", "semilla", "brillo", "espacio",
                 "movimiento_viento", "bombo_bpm", "bombo_patron", "bombo_difuso", "dinamica", "hueco_voz",
                 "fundido_in", "fundido_out", "acorde_fijo", "niveles", "archivo"}
CAPAS = {"pad", "sub", "viento", "cuerdas", "campanitas", "guitarra", "bombo"}
# Opciones de crear_video.py que se pueden poner en "video".
CLAVES_VIDEO = {"zoom", "calidad", "sin_foto", "foto", "texto_foto", "foto_inicio", "foto_dur", "foto_cada",
                "margen", "corte_minimo", "con_cortes", "sin_cortes", "musica_fundido", "nombre", "salida"}


def error(msg):
    sys.exit(f"\nError en video.json: {msg}")


def revisar_claves(dic, validas, donde):
    if not isinstance(dic, dict):
        error(f"'{donde}' tiene que ser un objeto {{...}}")
    for k in dic:
        if k not in validas:
            parecida = difflib.get_close_matches(k, validas, n=1)
            pista = f" ¿Quisiste decir '{parecida[0]}'?" if parecida else ""
            error(f"clave desconocida '{k}' en {donde}.{pista} Válidas: {', '.join(sorted(validas))}")


def leer_config(ruta: Path) -> dict:
    if not ruta.exists():
        sys.exit(f"No encuentro {ruta}. Copiá el bloque video.json de la ficha de Notion a la carpeta.")
    try:
        cfg = json.loads(ruta.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        error(f"no es JSON válido (línea {e.lineno}, columna {e.colno}): {e.msg}")
    revisar_claves(cfg, CLAVES, "la raíz")
    if cfg.get("modo") not in ("meditacion", "charla"):
        error("'modo' tiene que ser \"meditacion\" o \"charla\"")
    modo = cfg["modo"]

    fondo = cfg.get("fondo", {})
    revisar_claves(fondo, CLAVES_FONDO, "fondo")

    minis = cfg.get("miniaturas", [])
    if isinstance(minis, dict):
        minis = [minis]
    if not isinstance(minis, list):
        error("'miniaturas' tiene que ser una lista: [{\"titulo\": \"...\", \"subtitulo\": \"...\"}, ...]")
    for i, m in enumerate(minis, 1):
        revisar_claves(m, CLAVES_MINIATURA, f"miniaturas[{i}]")
        if not m.get("titulo"):
            error(f"a miniaturas[{i}] le falta 'titulo'")

    # musica: false/null = sin música; {} = parámetros por defecto; ausente = según el modo
    musica = cfg.get("musica", {} if modo == "meditacion" else False)
    if musica is True:
        musica = {}
    if musica not in (False, None):
        revisar_claves(musica, CLAVES_MUSICA, "musica")
        revisar_claves(musica.get("niveles", {}), CAPAS, "musica.niveles")
    else:
        musica = None

    video = cfg.get("video", {})
    revisar_claves(video, CLAVES_VIDEO, "video")

    mantener = cfg.get("mantener", [])
    if not isinstance(mantener, list):
        error("'mantener' tiene que ser una lista de tramos, por ejemplo [\"1:25-1:40\"]")

    return dict(modo=modo, audio=cfg.get("audio", "audio.wav"), fondo=fondo, miniaturas=minis,
                musica=musica, video=video, mantener=mantener)


def correr(cmd):
    """Corre un comando mostrando su salida en vivo; corta todo si falla."""
    r = subprocess.run([str(c) for c in cmd])
    if r.returncode != 0:
        sys.exit(f"\nFalló: {' '.join(map(str, cmd))}")


def duracion(archivo: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=noprint_wrappers=1:nokey=1", str(archivo)],
                       capture_output=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        sys.exit(f"No pude leer la duración de {archivo}:\n{r.stderr}")
    return float(r.stdout.strip())


def preparar_musica(musica: dict, segundos: int) -> Path:
    """Devuelve el WAV de música: el indicado en 'archivo' o musica.wav (generado si hace falta)."""
    if musica.get("archivo"):
        ruta = Path(musica["archivo"])
        if not ruta.is_absolute() and not ruta.exists():
            ruta = RAIZ / "music" / ruta          # también acepta un nombre de la carpeta music\
        if not ruta.exists():
            sys.exit(f"No existe la música indicada en 'archivo': {musica['archivo']}")
        return ruta

    destino, firma_ruta = Path("musica.wav"), Path("musica.json")
    firma = {"parametros": musica, "segundos": segundos}
    if destino.exists() and firma_ruta.exists():
        try:
            if json.loads(firma_ruta.read_text(encoding="utf-8")) == firma:
                print("-> Música: reutilizo musica.wav (mismos parámetros y duración)", flush=True)
                return destino
        except json.JSONDecodeError:
            pass
    if segundos > 3600:
        print("Aviso: la música se genera de hasta 60 min; el resto del video queda sin música.", flush=True)

    cmd = [sys.executable, GENERADOR, "--sesion", min(segundos, 3600), "-o", ".", "--nombre", "musica"]
    for k, v in musica.items():
        if k == "niveles":
            for capa, nivel in v.items():
                cmd += [f"--{capa}", nivel]
        elif k == "acorde_fijo":
            if v:
                cmd.append("--acorde-fijo")
        else:
            cmd += [f"--{k.replace('_', '-')}", v]
    print(f"-> Generando música ({segundos/60:.1f} min)... (tarda un rato)", flush=True)
    firma_ruta.unlink(missing_ok=True)
    correr(cmd)
    firma_ruta.write_text(json.dumps(firma, ensure_ascii=False, indent=2), encoding="utf-8")
    return destino


def flags(opciones: dict):
    """{'sin_foto': True, 'zoom': 0.05} -> ['--sin-foto', '--zoom', '0.05']"""
    out = []
    for k, v in opciones.items():
        flag = f"--{k.replace('_', '-')}"
        if v is True:
            out.append(flag)
        elif v not in (False, None):
            out += [flag, v]
    return out


def hacer_miniaturas(cfg, salida: Path):
    if not cfg["miniaturas"]:
        print("-> Sin miniaturas (la lista 'miniaturas' está vacía)")
        return
    for i, m in enumerate(cfg["miniaturas"], 1):
        archivo = salida / f"miniatura-{i}.jpg"
        cmd = [sys.executable, AQUI / "miniatura.py", "--tipo", cfg["modo"], "--titulo", m["titulo"],
               "--salida", archivo]
        for k in ("subtitulo", "fondo", "foto", "recorte"):
            if m.get(k):
                cmd += [f"--{k}", m[k]]
        print(f"-> Miniatura {i}: {m['titulo'].replace('|', ' / ')}", flush=True)
        correr(cmd)


def main():
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(errors="replace")
        except Exception:
            pass
    p = argparse.ArgumentParser(description="Video completo (música + mp4 + miniaturas) desde video.json.")
    p.add_argument("carpeta", nargs="?", default=".", help="Carpeta del proyecto (default: la actual)")
    p.add_argument("--json", default="video.json", help="Archivo de configuración (default: video.json)")
    p.add_argument("--solo-miniaturas", action="store_true", help="Rehacer solo las miniaturas")
    a = p.parse_args()

    carpeta = Path(a.carpeta).resolve()
    if not carpeta.is_dir():
        sys.exit(f"No existe la carpeta: {carpeta}")
    os.chdir(carpeta)          # crear_video.py nombra el video según la carpeta actual
    cfg = leer_config(Path(a.json))
    salida = Path(cfg["video"].get("salida", "listo"))
    print(f"== video | {carpeta.name} | modo: {cfg['modo']}", flush=True)

    # Las miniaturas van primero (tardan segundos) para poder mirarlas mientras se arma el video.
    hacer_miniaturas(cfg, salida)
    if a.solo_miniaturas:
        return
    if cfg["miniaturas"]:
        print(f"   miniaturas listas en {(carpeta / salida).resolve()} (ya las podés mirar)", flush=True)

    audio = Path(cfg["audio"])
    if not audio.exists():
        sys.exit(f"No existe el audio: {carpeta / audio}")

    cmd = [sys.executable, AQUI / "crear_video.py", audio, "--modo", cfg["modo"]]
    fondo = cfg["fondo"]
    if fondo.get("titulo"):
        cmd += ["--titulo", fondo["titulo"]]
        for k in ("subtitulo", "estilo", "fuente_subtitulo"):
            if fondo.get(k):
                cmd += [f"--{k.replace('_', '-')}", fondo[k]]
        if fondo.get("sombra"):
            cmd.append("--sombra")
    elif not Path("fondo.png").exists():
        sys.exit("Falta fondo.titulo en video.json (o un fondo.png ya hecho en la carpeta).")
    for rango in cfg["mantener"]:
        cmd += ["--mantener", rango]
    cmd += flags(cfg["video"])

    if cfg["musica"] is not None:
        segundos = math.ceil(duracion(audio)) + 1
        cmd += ["--musica", preparar_musica(cfg["musica"], segundos)]

    correr(cmd)
    print(f"\nTodo listo en: {(carpeta / salida).resolve()}")


if __name__ == "__main__":
    main()

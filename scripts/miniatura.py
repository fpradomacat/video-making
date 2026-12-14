#!/usr/bin/env python3
"""
miniatura.py - Genera la miniatura de YouTube (PNG 1280x720) de meditawork.

Requisitos: Python 3 y Pillow (pip install pillow). ffmpeg solo si el fondo es un video.

Uso:
  python miniatura.py --tipo charla --titulo "Estados|alterados" --subtitulo "sin sustancias"
  python miniatura.py --tipo meditacion --titulo "Soltar" --subtitulo "antes de dormir"

  - El título tiene 1 o 2 líneas: separalas con | (o con " / "). Si no las separás
    y no entra en una, se parte solo en 2.
  - charla:     fondo dia_limpio.png + degradado oscuro + foto en círculo, etiqueta "CHARLA".
  - meditacion: fondo noche_limpio.png, etiqueta "MEDITACIÓN GUIADA".
  - Si el título pasa de 820 px de ancho, se achica la letra.

Forma vieja (la que usa crear_video.py), sigue funcionando:
  python miniatura.py fondo.png "Título" --estilo noche|dia [--salida X]
  (noche = meditacion, dia = charla; el archivo pasado se usa como fondo)
"""
import argparse
import re
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent if AQUI.name.lower() == "scripts" else AQUI
ANCHO, ALTO = 1280, 720
EXT_VIDEO = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}

FUENTES = RAIZ / "fuentes"
POPPINS = FUENTES / "Poppins"
CRIMSON = FUENTES / "CrimsonText"
F_ETIQUETA = POPPINS / "Poppins-Medium.ttf"
F_LOGO_1 = POPPINS / "Poppins-Bold.ttf"       # "medita"
F_LOGO_2 = POPPINS / "Poppins-Light.ttf"      # "work"
F_TITULO = CRIMSON / "CrimsonText-Bold.ttf"
F_SUBTITULO = CRIMSON / "CrimsonText-SemiBold.ttf"
FOTO = RAIZ / "foto" / "avatar-actual.jpg"
# Recorte cuadrado de la foto (x1, y1, x2, y2): centrado en la cara y dejando fuera del
# círculo el fondo liso y los cortes rectos de la remera (abajo y a la izquierda).
RECORTE_FOTO = (208, 190, 828, 810)

CREMA = "#FFF7E8"
DORADO = "#FFCD82"
AZUL_ETIQUETA = "#103A48"
SOMBRA = (0x00, 0x14, 0x1E, 170)   # 4 px abajo, desenfoque 8
DEGRADADO = (0x06, 0x1C, 0x28)     # charla: alfa 110 a la izquierda, 0 al 85% del ancho
ANCHO_MAX_TITULO = 820

# Diseño por tipo. Títulos: (tamaño, x, [líneas base]) para 1 y 2 líneas.
DISENO = {
    "charla": {
        "fondo": RAIZ / "fondos" / "dia_limpio.png",
        "etiqueta": "CHARLA",
        "titulo": {1: (160, 64, [450]), 2: (160, 64, [300, 450])},
        "subtitulo": (84, 72, 550),
        "degradado": True,
        "foto": True,
    },
    "meditacion": {
        "fondo": RAIZ / "fondos" / "noche_limpio.png",
        "etiqueta": "MEDITACIÓN GUIADA",
        # 2 líneas no viene en el diseño: 140 px, terminando en la línea base de 1 línea
        # y dejando aire debajo de la etiqueta.
        "titulo": {1: (270, 62, [390]), 2: (140, 62, [265, 390])},
        "subtitulo": (100, 72, 505),
        "degradado": False,
        "foto": False,
    },
}


def fuente(ruta: Path, tam: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(str(ruta), tam)
    except OSError:
        sys.exit(f"Falta la fuente {ruta} (ver LEEME.txt, sección MINIATURA).")


def extraer_frame(video: Path, segundo: float = 3.0) -> Image.Image:
    tmp = Path(tempfile.mkdtemp()) / "frame.png"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(segundo), "-i", str(video),
                    "-frames:v", "1", str(tmp)], check=True)
    return Image.open(tmp).convert("RGB")


def reparar_marca(img):
    """Borra una pequeña marca vertical sobrante en (273,80) que dejó un elemento de Canva."""
    if img.size != (1920, 1080):
        return img
    img = img.copy()
    caja = (258, 58, 292, 102)
    img.paste(img.crop((296, caja[1], 296 + (caja[2] - caja[0]), caja[3])), (caja[0], caja[1]))
    return img


def cubrir(img: Image.Image, ancho: int, alto: int) -> Image.Image:
    """Escala y recorta al centro para llenar ancho x alto (como 'cover')."""
    r = max(ancho / img.width, alto / img.height)
    nuevo = img.resize((round(img.width * r), round(img.height * r)), Image.LANCZOS)
    x = (nuevo.width - ancho) // 2
    y = (nuevo.height - alto) // 2
    return nuevo.crop((x, y, x + ancho, y + alto))


def degradado(img: Image.Image) -> Image.Image:
    """Oscurece de izquierda (alfa 110) a derecha (alfa 0 al 85% del ancho)."""
    fin = int(ANCHO * 0.85)
    fila = Image.new("L", (ANCHO, 1))
    fila.putdata([round(110 * (1 - x / fin)) if x < fin else 0 for x in range(ANCHO)])
    capa = Image.new("RGBA", (ANCHO, ALTO), DEGRADADO + (0,))
    capa.putalpha(fila.resize((ANCHO, ALTO)))
    return Image.alpha_composite(img, capa)


def con_sombra(img: Image.Image, textos) -> Image.Image:
    """textos: [(x, y_base, texto, fuente, color)]. Sombra #00141E 170/255, 4 px abajo, blur 8."""
    mascara = Image.new("L", img.size, 0)
    dm = ImageDraw.Draw(mascara)
    for x, y, t, f, _ in textos:
        dm.text((x, y + 4), t, font=f, fill=SOMBRA[3], anchor="ls")
    sombra = Image.new("RGBA", img.size, SOMBRA[:3] + (0,))
    sombra.putalpha(mascara.filter(ImageFilter.GaussianBlur(8)))
    img = Image.alpha_composite(img, sombra)
    d = ImageDraw.Draw(img)
    for x, y, t, f, color in textos:
        d.text((x, y), t, font=f, fill=color, anchor="ls")
    return img


def etiqueta(img: Image.Image, texto: str):
    """Píldora crema en (70,60), alto 68, radio 34, margen 28; Poppins Medium 34."""
    f = fuente(F_ETIQUETA, 34)
    x, y, alto, margen = 70, 60, 68, 28
    ancho = round(f.getlength(texto)) + 2 * margen
    # Supersampling x4 para que el borde redondeado quede suave
    s = 4
    pil = Image.new("RGBA", (ancho * s, alto * s), (0, 0, 0, 0))
    ImageDraw.Draw(pil).rounded_rectangle((0, 0, ancho * s - 1, alto * s - 1), radius=34 * s, fill=CREMA)
    img.alpha_composite(pil.resize((ancho, alto), Image.LANCZOS), (x, y))
    # Centrado vertical por la tinta (son mayúsculas: sin descendentes)
    arriba, abajo = f.getbbox(texto, anchor="ls")[1::2]
    base = y + alto / 2 - (arriba + abajo) / 2
    ImageDraw.Draw(img).text((x + margen, base), texto, font=f, fill=AZUL_ETIQUETA, anchor="ls")


def logo(img: Image.Image):
    """'medita' Poppins Bold + 'work' Poppins Light, 38 px, en x=72, línea base 668."""
    f1, f2 = fuente(F_LOGO_1, 38), fuente(F_LOGO_2, 38)
    d = ImageDraw.Draw(img)
    d.text((72, 668), "medita", font=f1, fill=CREMA, anchor="ls")
    d.text((72 + f1.getlength("medita"), 668), "work", font=f2, fill=CREMA, anchor="ls")


def foto_circular(img: Image.Image, ruta: Path, recorte=RECORTE_FOTO):
    """Recorte cuadrado de la foto en un círculo de 300 px centrado en (1100,500), borde crema 10 px."""
    if not ruta.exists():
        sys.exit(f"Falta la foto: {ruta}")
    diam, borde, cx, cy, s = 300, 10, 1100, 500, 4
    cara = Image.open(ruta).convert("RGB").crop(recorte).resize((diam * s, diam * s), Image.LANCZOS)
    mascara = Image.new("L", (diam * s, diam * s), 0)
    ImageDraw.Draw(mascara).ellipse((0, 0, diam * s - 1, diam * s - 1), fill=255)
    circulo = Image.new("RGBA", (diam * s, diam * s), (0, 0, 0, 0))
    circulo.paste(cara, (0, 0), mascara)
    # El borde va por dentro: el círculo entero mide 300 px
    ImageDraw.Draw(circulo).ellipse((0, 0, diam * s - 1, diam * s - 1), outline=CREMA, width=borde * s)
    img.alpha_composite(circulo.resize((diam, diam), Image.LANCZOS), (cx - diam // 2, cy - diam // 2))


def lineas_titulo(titulo: str):
    lineas = [l.strip() for l in re.split(r"\||\\n| / ", titulo) if l.strip()]
    if not 1 <= len(lineas) <= 2:
        sys.exit("El título tiene que tener 1 o 2 líneas (separadas con |).")
    return lineas


def fuente_titulo(lineas, tam):
    """Achica la letra hasta que la línea más ancha entre en 820 px."""
    while True:
        f = fuente(F_TITULO, tam)
        if max(f.getlength(l) for l in lineas) <= ANCHO_MAX_TITULO or tam <= 40:
            return f
        tam -= 2


def acomodar_titulo(lineas, disenos):
    """Si el título viene en 1 línea con varias palabras, prueba también partirlo en 2
    (el corte que deja la línea más ancha lo más corta posible) y se queda con lo que dé
    letra más grande; si empatan, 1 línea. Devuelve (lineas, fuente, x, bases)."""
    opciones = [lineas]
    palabras = lineas[0].split()
    if len(lineas) == 1 and len(palabras) > 1:
        f = fuente(F_TITULO, 100)
        cortes = [[" ".join(palabras[:i]), " ".join(palabras[i:])] for i in range(1, len(palabras))]
        opciones.append(min(cortes, key=lambda c: max(f.getlength(l) for l in c)))
    mejor = None
    for ls in opciones:
        tam, x, bases = disenos[len(ls)]
        f = fuente_titulo(ls, tam)
        if mejor is None or f.size > mejor[1].size:
            mejor = (ls, f, x, bases)
    return mejor


def generar(tipo, titulo, subtitulo="", fondo=None, foto=FOTO, recorte=RECORTE_FOTO) -> Image.Image:
    dis = DISENO[tipo]
    fondo = Path(fondo) if fondo else dis["fondo"]
    if not fondo.exists():
        sys.exit(f"No existe el fondo: {fondo}")
    img = extraer_frame(fondo) if fondo.suffix.lower() in EXT_VIDEO else Image.open(fondo).convert("RGB")
    img = cubrir(reparar_marca(img), ANCHO, ALTO).convert("RGBA")
    if dis["degradado"]:
        img = degradado(img)
    if dis["foto"]:
        foto_circular(img, Path(foto), recorte)

    lineas, f, x, bases = acomodar_titulo(lineas_titulo(titulo), dis["titulo"])
    textos = [(x, y, l, f, CREMA) for l, y in zip(lineas, bases)]
    if subtitulo:
        tam_s, xs, ys = dis["subtitulo"]
        textos.append((xs, ys, subtitulo, fuente(F_SUBTITULO, tam_s), DORADO))
    img = con_sombra(img, textos)

    etiqueta(img, dis["etiqueta"])
    logo(img)
    return img.convert("RGB")


def slug(texto: str) -> str:
    """'Respirá|y soltá' -> 'respira_y_solta' (minúsculas, sin acentos, guiones bajos)."""
    t = unicodedata.normalize("NFKD", texto.replace("|", " ").replace("/", " "))
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    t = re.sub(r"[^a-z0-9]+", "_", t).strip("_")
    return t or "sin_texto"


def main():
    p = argparse.ArgumentParser(description="Miniatura de YouTube de meditawork (PNG 1280x720).")
    p.add_argument("fondo_viejo", nargs="?", help=argparse.SUPPRESS)    # forma vieja: fondo
    p.add_argument("titulo_viejo", nargs="?", help=argparse.SUPPRESS)   # forma vieja: título
    p.add_argument("--tipo", choices=["charla", "meditacion"], help="charla o meditacion")
    p.add_argument("--titulo", help="1 o 2 líneas, separadas con |")
    p.add_argument("--subtitulo", default="", help="1 línea")
    p.add_argument("--fondo", help="Otro fondo (default: dia_limpio.png en charla, noche_limpio.png en meditación)")
    p.add_argument("--foto", default=str(FOTO), help="Foto para el círculo de charla (default: foto/avatar-actual.jpg)")
    p.add_argument("--recorte", help="Recorte cuadrado de la foto: X1,Y1,X2,Y2 (default: el de avatar-actual.jpg)")
    p.add_argument("--salida", help="Archivo de salida (default: listo/miniatura-<titulo>.png en la carpeta actual)")
    p.add_argument("--estilo", choices=["noche", "dia"], help=argparse.SUPPRESS)  # compatibilidad
    for viejo in ("--fuente", "--color", "--tiempo", "--oscurecer", "--ancho-texto", "--posicion"):
        p.add_argument(viejo, help=argparse.SUPPRESS)                           # aceptadas, sin efecto
    p.add_argument("--mayusculas", action="store_true", help=argparse.SUPPRESS)
    a = p.parse_args()

    titulo = a.titulo or a.titulo_viejo
    fondo = a.fondo or a.fondo_viejo
    tipo = a.tipo or {"noche": "meditacion", "dia": "charla"}.get(a.estilo or "")
    if not tipo and fondo:
        tipo = "meditacion" if "noche" in Path(fondo).stem.lower() else "charla"
    if not tipo or not titulo:
        p.error("faltan --tipo y --titulo")

    recorte = tuple(int(v) for v in a.recorte.split(",")) if a.recorte else RECORTE_FOTO
    img = generar(tipo, titulo, a.subtitulo, fondo, a.foto, recorte)
    salida = Path(a.salida) if a.salida else Path.cwd() / "listo" / f"miniatura-{slug(titulo)}.png"
    salida.parent.mkdir(parents=True, exist_ok=True)
    img.save(salida, quality=92)
    print(f"Listo: {salida}")


if __name__ == "__main__":
    main()

"""
Normaliza los nombres de materias del Excel de construccion ANTES de generar
el SQL. El archivo original no se modifica.

Uso:
    python scripts/normalizar_planes_estudio.py

Salida:
    A-Documentacion/C-Construccion/eGraduados_Construccion_PlanesEstudio_NORMALIZADO.xlsx

En cada hoja de plan se reemplaza la columna E (`Nombre materia`) por el
nombre canonico. Se agregan dos columnas de auditoria: H (`nombre_original`)
e I (`nombre_normalizado`, clave sin acentos/caso/espacios dobles).

Las correcciones de tipeo NO se infieren por similitud: se toman solo de
`scripts/planes_estudio/mapas/correcciones_nombres.csv`, que es editable.
"""

from __future__ import annotations

import csv
import re
import unicodedata
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

import openpyxl

BASE = Path(__file__).resolve().parent
PROJECT = BASE.parent
EXCEL = (
    PROJECT.parent
    / "A-Documentacion"
    / "C-Construccion"
    / "eGraduados_Construccion_PlanesEstudio.xlsx"
)
EXCEL_NORMALIZADO = EXCEL.with_name(EXCEL.stem + "_NORMALIZADO.xlsx")
OUT = BASE / "planes_estudio"

ARCHIVO_CORRECCIONES = OUT / "mapas" / "correcciones_nombres.csv"
ARCHIVO_INFORME = OUT / "informe_normalizacion.md"
ARCHIVO_CSV = OUT / "informe_normalizacion.csv"

COLUMNAS_CORRECCIONES = ["nombre_original", "nombre_corregido", "motivo"]

# Correcciones de alta confianza detectadas al revisar el Excel. Se pueden
# editar o eliminar libremente; el normalizador respeta el archivo si existe.
CORRECCIONES_INICIALES = [
    ("Introducciónal Conocimiento Científico", "Introducción al Conocimiento Científico", "falta espacio"),
    ("Introducciónal Derecho", "Introducción al Derecho", "falta espacio"),
    ("Legisltación Turística, Patrimonial y Ambiental", "Legislación Turística, Patrimonial y Ambiental", "tipeo"),
    ("Formualción y Evaluación de Proyectos Turísticos", "Formulación y Evaluación de Proyectos Turísticos", "tipeo"),
    ("Opatativa 2", "Optativa 2", "tipeo"),
    ("Parques Nacionales, Áreas Protegias y Uso Público", "Parques Nacionales, Áreas Protegidas y Uso Público", "tipeo"),
    ("Mercadotecnica, Marketing y Promoción Turística", "Mercadotecnia, Marketing y Promoción Turística", "tipeo"),
    ("Semnario de Análisis de la Práctica Profesional", "Seminario de Análisis de la Práctica Profesional", "tipeo"),
    ("Semnario de Familia", "Seminario de Familia", "tipeo"),
    ("Semnario de Hardware y Redes de Datos", "Seminario de Hardware y Redes de Datos", "tipeo"),
    ("Semnario de Investigación Psicopedagógica", "Seminario de Investigación Psicopedagógica", "tipeo"),
    ("Semnario de Sistemas", "Seminario de Sistemas", "tipeo"),
    ("Semnario de Teoría y Filosofía de la Historia", "Seminario de Teoría y Filosofía de la Historia", "tipeo"),
    ("Gestión de Proyecto de Software", "Gestión de Proyectos de Software", "falta plural"),
    ("Dinámica y Control de Procesoso", "Dinámica y Control de Procesos", "letra sobrante"),
    ("Ciencia Universidad y Sociedad", "Ciencia, Universidad y Sociedad", "falta coma"),
    ("Ciencia, Univerisdad y Sociedad", "Ciencia, Universidad y Sociedad", "tipeo"),
    ("Sociología Rural y Urbana", "Sociología, Rural y Urbana", "falta coma"),
    ("Operaciones Unitaris III", "Operaciones Unitarias III", "tipeo"),
]


def normalizar(texto: object) -> str:
    """Clave de busqueda: NFKD, sin diacriticos, casefold y espacios colapsados."""
    if texto is None:
        return ""
    valor = unicodedata.normalize("NFKD", str(texto))
    valor = "".join(ch for ch in valor if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", valor).strip().casefold()


def tiene_acento(texto: str) -> bool:
    return any(unicodedata.normalize("NFD", ch)[1:] for ch in texto if ch.isalpha())


def leer_csv(ruta: Path, columnas: list[str]) -> list[dict[str, str]]:
    with ruta.open("r", encoding="utf-8-sig", newline="") as archivo:
        return [
            {columna: (fila.get(columna) or "").strip() for columna in columnas}
            for fila in csv.DictReader(archivo)
        ]


def escribir_csv(ruta: Path, columnas: list[str], filas: list[dict[str, str]]) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("w", encoding="utf-8", newline="") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=columnas)
        escritor.writeheader()
        escritor.writerows(filas)


def preparar_correcciones() -> dict[str, str]:
    if not ARCHIVO_CORRECCIONES.exists():
        escribir_csv(
            ARCHIVO_CORRECCIONES,
            COLUMNAS_CORRECCIONES,
            [
                {
                    "nombre_original": original,
                    "nombre_corregido": corregido,
                    "motivo": motivo,
                }
                for original, corregido, motivo in CORRECCIONES_INICIALES
            ],
        )
    return {
        fila["nombre_original"]: fila["nombre_corregido"]
        for fila in leer_csv(ARCHIVO_CORRECCIONES, COLUMNAS_CORRECCIONES)
        if fila["nombre_original"] and fila["nombre_corregido"]
    }


def elegir_canonical(variantes: dict[str, Counter]) -> dict[str, str]:
    """El nombre mas frecuente; en empate, el acentuado."""
    canonical: dict[str, str] = {}
    for normal, conteo in variantes.items():
        candidatos = sorted(
            conteo.items(),
            key=lambda item: (-item[1], not tiene_acento(item[0]), item[0]),
        )
        canonical[normal] = candidatos[0][0]
    return canonical


def sospechosos(nombres: list[str]) -> list[tuple[str, str, float]]:
    resultados = []
    nombres_unicos = sorted(set(nombres))
    for i, nombre in enumerate(nombres_unicos):
        for otro in nombres_unicos[i + 1 :]:
            if normalizar(nombre) == normalizar(otro):
                continue
            proporcion = SequenceMatcher(None, normalizar(nombre), normalizar(otro)).ratio()
            if proporcion >= 0.92:
                resultados.append((nombre, otro, proporcion))
    resultados.sort(key=lambda item: -item[2])
    return resultados[:40]


def escribir_informes(
    variantes: dict[str, Counter],
    canonical: dict[str, str],
    codigos_por_original: dict[str, set[str]],
    correcciones: dict[str, str],
    aplicadas: Counter,
    filas_totales: int,
) -> None:
    filas_csv = []
    for normal, conteo in sorted(variantes.items()):
        for nombre, cantidad in sorted(conteo.items(), key=lambda item: (-item[1], item[0])):
            filas_csv.append(
                {
                    "nombre_original": nombre,
                    "nombre_corregido": correcciones.get(nombre, nombre),
                    "nombre_normalizado": normal,
                    "nombre_canonical": canonical[normal],
                    "cantidad": str(cantidad),
                    "codigos": " ".join(sorted(codigos_por_original.get(nombre, set()))),
                }
            )
    escribir_csv(
        ARCHIVO_CSV,
        [
            "nombre_original",
            "nombre_corregido",
            "nombre_normalizado",
            "nombre_canonical",
            "cantidad",
            "codigos",
        ],
        filas_csv,
    )

    lineas = [
        "# Informe de normalizacion de nombres de materias",
        "",
        "Generado por `scripts/normalizar_planes_estudio.py` antes de escribir el SQL.",
        "El Excel original no se modifica; se genera `eGraduados_Construccion_PlanesEstudio_NORMALIZADO.xlsx`.",
        "",
        f"- Filas de materias procesadas: {filas_totales}",
        f"- Variantes originales: {sum(len(c) for c in variantes.values())}",
        f"- Nombres normalizados: {len(variantes)}",
        f"- Grupos unificados por acentos/caso/espacios: {sum(1 for c in variantes.values() if len(c) > 1)}",
        f"- Correcciones de tipeo aplicadas: {sum(aplicadas.values())}",
        "",
        "## Correcciones aplicadas (mapa editable)",
        "",
        "| Original | Corregido | Filas | Motivo |",
        "|---|---|---:|---|",
    ]
    motivos = {fila["nombre_original"]: fila["motivo"] for fila in leer_csv(ARCHIVO_CORRECCIONES, COLUMNAS_CORRECCIONES)}
    for nombre, cantidad in sorted(aplicadas.items()):
        lineas.append(
            f"| {nombre} | {correcciones[nombre]} | {cantidad} | {motivos.get(nombre, '')} |"
        )

    lineas.extend(
        [
            "",
            "## Variantes unificadas al mismo nombre canonico",
            "",
            "| Nombre canonico | Variantes originales | Codigos |",
            "|---|---|---|",
        ]
    )
    for normal, conteo in sorted(variantes.items()):
        if len(conteo) <= 1:
            continue
        variantes_txt = " / ".join(
            f"`{nombre}` ({n})" for nombre, n in sorted(conteo.items(), key=lambda item: (-item[1], item[0]))
        )
        codigos = set()
        for nombre in conteo:
            codigos.update(codigos_por_original.get(nombre, set()))
        codigos_txt = ", ".join(sorted(codigos)) or "sin codigo"
        lineas.append(f"| {canonical[normal]} | {variantes_txt} | {codigos_txt} |")

    lineas.extend(
        [
            "",
            "## Sospechosos restantes (NO se fusionan automaticamente)",
            "",
            "| Nombre A | Nombre B | Similitud |",
            "|---|---|---:|",
        ]
    )
    for uno, dos, proporcion in sospechosos(list({nombre for c in variantes.values() for nombre in c})):
        lineas.append(f"| {uno} | {dos} | {proporcion:.2f} |")

    lineas.extend(
        [
            "",
            "Regla: NFKD + sin diacriticos + casefold + espacios colapsados. "
            "El nombre canonico es la variante mas frecuente (en empate, la acentuada). "
            "Los pares I/II, III, etc. se conservan como materias distintas.",
            "",
        ]
    )
    ARCHIVO_INFORME.write_text("\n".join(lineas), encoding="utf-8")


def main() -> None:
    if not EXCEL.exists():
        raise SystemExit(f"No se encontro el Excel: {EXCEL}")

    correcciones = preparar_correcciones()
    libro = openpyxl.load_workbook(EXCEL)
    variantes: dict[str, Counter] = defaultdict(Counter)
    codigos_por_original: dict[str, set[str]] = defaultdict(set)
    aplicadas: Counter = Counter()
    filas_totales = 0

    for hoja in libro.worksheets[1:]:
        hoja.cell(row=2, column=8, value="nombre_original")
        hoja.cell(row=2, column=9, value="nombre_normalizado")
        for numero in range(3, hoja.max_row + 1):
            celda = hoja.cell(row=numero, column=5)
            if celda.value is None or not str(celda.value).strip():
                continue
            original = str(celda.value).strip()
            corregido = correcciones.get(original, original)
            if corregido != original:
                aplicadas[original] += 1
            normal = normalizar(corregido)
            variantes[normal][corregido] += 1
            codigo_original = hoja.cell(row=numero, column=4).value
            if codigo_original is not None and str(codigo_original).strip():
                codigos_por_original[corregido].add(str(codigo_original).strip())
            celda.value = corregido
            hoja.cell(row=numero, column=8, value=original)
            hoja.cell(row=numero, column=9, value=normal)
            filas_totales += 1

    canonical = elegir_canonical(variantes)
    for hoja in libro.worksheets[1:]:
        for numero in range(3, hoja.max_row + 1):
            normal = hoja.cell(row=numero, column=9).value
            if normal:
                hoja.cell(row=numero, column=5, value=canonical[str(normal)])

    libro.save(EXCEL_NORMALIZADO)
    libro.close()
    escribir_informes(variantes, canonical, codigos_por_original, correcciones, aplicadas, filas_totales)

    print(f"Original: {EXCEL.name} (sin modificaciones)")
    print(f"Normalizado: {EXCEL_NORMALIZADO.name}")
    print(f"Filas procesadas: {filas_totales}")
    print(f"Nombres normalizados: {len(variantes)}")
    print(f"Grupos unificados: {sum(1 for c in variantes.values() if len(c) > 1)}")
    print(f"Correcciones aplicadas: {sum(aplicadas.values())}")
    print(f"Informe: {ARCHIVO_INFORME}")


if __name__ == "__main__":
    main()

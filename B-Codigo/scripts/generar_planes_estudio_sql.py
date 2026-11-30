"""
Genera el SQL de carga de planes de estudio y materias desde el Excel
NORMALIZADO (paso previo: scripts/normalizar_planes_estudio.py).

Uso:
    python scripts/normalizar_planes_estudio.py
    python scripts/generar_planes_estudio_sql.py

Este script NO normaliza nombres: lee el nombre canonico de la columna E y la
clave normalizada de la columna I del Excel normalizado.

Los mapas de `scripts/planes_estudio/mapas/` son editables: el generador los
respeta y solo agrega las filas que faltan. Si se cambia un codigo en el mapa
despues de haber cargado la base, `renombrar_planes.sql` permite actualizar
todas las tablas que referencian al plan.
"""

from __future__ import annotations

import csv
import hashlib
import re
from collections import defaultdict
from pathlib import Path

import openpyxl

BASE = Path(__file__).resolve().parent
PROJECT = BASE.parent
EXCEL = (
    PROJECT.parent
    / "A-Documentacion"
    / "C-Construccion"
    / "eGraduados_Construccion_PlanesEstudio_NORMALIZADO.xlsx"
)
OUT = BASE / "planes_estudio"
MAPAS = OUT / "mapas"

ARCHIVO_SQL = BASE / "planes_estudio.sql"
ARCHIVO_RENOMBRAR = OUT / "renombrar_planes.sql"
ARCHIVO_INFORME_CARGA = OUT / "informe_carga.md"

MAPA_PLANES = MAPAS / "codigos_plan.csv"
MAPA_CARRERAS = MAPAS / "alias_carreras.csv"
MAPA_MATERIAS = MAPAS / "codigos_materia.csv"
MAPA_INTERMEDIOS = MAPAS / "titulos_intermedios.csv"

COLUMNAS_PLANES = ["hoja", "carrera", "anio", "codigo_plan", "codigo_original", "origen"]
COLUMNAS_CARRERAS = ["codigo_excel", "codigo_carrera"]
COLUMNAS_MATERIAS = ["nombre_normalizado", "codigo_materia", "accion"]
COLUMNAS_INTERMEDIOS = ["hoja", "es_titulo_intermedio"]

SUFIJO_INTERMEDIO = "_TITULO_INTERMEDIO"
NO_CODIGO = {"", "no encontrado", "x", "none", "-"}
CUATRIMESTRES = {"1": "1er", "2": "2do", "A": "A"}


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------


def sql_str(valor: object) -> str:
    """Escapa un valor para MySQL."""
    if valor is None:
        return "NULL"
    if isinstance(valor, bool):
        return "1" if valor else "0"
    if isinstance(valor, int):
        return str(valor)
    texto = str(valor).replace("\\", "\\\\").replace("'", "''")
    return "'" + texto + "'"


def entero(valor: object) -> int | None:
    if valor is None:
        return None
    texto = str(valor).strip()
    return int(texto) if re.fullmatch(r"\d+", texto) else None


def codigo_digitos(valor: object) -> str | None:
    if valor is None:
        return None
    texto = str(valor).strip()
    if re.fullmatch(r"\d+", texto):
        return str(int(texto)).zfill(4)
    return None


def codigo_sintetico(nombre_normalizado: str) -> str:
    """Codigo estable para materias que no tienen codigo en ninguna hoja."""
    digest = hashlib.sha256(nombre_normalizado.encode("utf-8")).hexdigest()[:8]
    return f"MAT-{digest.upper()}"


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


def preparar_mapas() -> tuple[
    dict[str, dict[str, str]], dict[str, str], dict[str, dict[str, str]], dict[str, bool]
]:
    """Crea los mapas si no existen y devuelve su contenido."""
    if not MAPA_PLANES.exists():
        escribir_csv(MAPA_PLANES, COLUMNAS_PLANES, [])
    if not MAPA_CARRERAS.exists():
        escribir_csv(
            MAPA_CARRERAS,
            COLUMNAS_CARRERAS,
            [{"codigo_excel": "TUGAU", "codigo_carrera": ""}],
        )
    if not MAPA_MATERIAS.exists():
        escribir_csv(MAPA_MATERIAS, COLUMNAS_MATERIAS, [])
    if not MAPA_INTERMEDIOS.exists():
        escribir_csv(
            MAPA_INTERMEDIOS,
            COLUMNAS_INTERMEDIOS,
            [
                {"hoja": "069- Tec Anal Quim 2023", "es_titulo_intermedio": "1"},
                {"hoja": "093 - Enfermero 2017", "es_titulo_intermedio": "1"},
            ],
        )

    planes = {fila["hoja"]: fila for fila in leer_csv(MAPA_PLANES, COLUMNAS_PLANES)}
    carreras = {
        fila["codigo_excel"]: fila["codigo_carrera"]
        for fila in leer_csv(MAPA_CARRERAS, COLUMNAS_CARRERAS)
        if fila["codigo_excel"]
    }
    materias = {
        fila["nombre_normalizado"]: fila
        for fila in leer_csv(MAPA_MATERIAS, COLUMNAS_MATERIAS)
        if fila["nombre_normalizado"]
    }
    intermedios = {
        fila["hoja"]: fila["es_titulo_intermedio"].casefold() in {"1", "si", "sí", "true", "y"}
        for fila in leer_csv(MAPA_INTERMEDIOS, COLUMNAS_INTERMEDIOS)
        if fila["hoja"]
    }
    return planes, carreras, materias, intermedios


# ---------------------------------------------------------------------------
# Lectura del Excel normalizado
# ---------------------------------------------------------------------------


def leer_indice(libro: openpyxl.Workbook) -> dict[tuple[str, str], str]:
    hoja = libro.worksheets[0]
    indice: dict[tuple[str, str], str] = {}
    for fila in hoja.iter_rows(min_row=5, values_only=True):
        valores = list(fila) + [None] * 7
        carrera = str(valores[1]).strip() if valores[1] is not None else ""
        anio = str(valores[3]).strip() if valores[3] is not None else ""
        codigo = str(valores[4]).strip() if valores[4] is not None else ""
        if not carrera or codigo.casefold() in NO_CODIGO:
            continue
        indice[(carrera, anio)] = codigo
    return indice


def leer_planes(libro: openpyxl.Workbook) -> list[dict[str, object]]:
    """Lee las hojas de plan del Excel ya normalizado (columnas E, H e I)."""
    planes: list[dict[str, object]] = []
    for hoja in libro.worksheets[1:]:
        cabecera = list(next(hoja.iter_rows(min_row=1, max_row=1, values_only=True))) + [None] * 9
        if hoja.title.startswith("001"):
            carrera, anio = "001", "2006"
        else:
            carrera = str(cabecera[1]).strip() if cabecera[1] is not None else ""
            anio = str(cabecera[2]).strip() if cabecera[2] is not None else ""

        filas = []
        for numero, fila in enumerate(hoja.iter_rows(min_row=3, values_only=True), 3):
            valores = list(fila) + [None] * 9
            nombre = valores[4]
            if nombre is None or not str(nombre).strip():
                continue
            nombre_normalizado = str(valores[8]).strip() if valores[8] is not None else ""
            nombre_original = str(valores[7]).strip() if valores[7] is not None else str(nombre)
            if not nombre_normalizado:
                raise SystemExit(
                    f"Falta nombre_normalizado en {hoja.title!r} fila {numero}. "
                    "Ejecutar primero scripts/normalizar_planes_estudio.py."
                )
            filas.append(
                {
                    "fila": numero,
                    "codigo_excel": valores[3],
                    "nombre": str(nombre).strip(),
                    "nombre_original": nombre_original,
                    "nombre_normalizado": nombre_normalizado,
                    "anio": entero(valores[1]),
                    "cuatrimestre": (
                        CUATRIMESTRES.get(str(valores[2]).strip())
                        if valores[2] is not None
                        else None
                    ),
                    "requisito": 1 if str(valores[5] or "").strip().upper() in {"S", "SI", "Y", "1"} else 0,
                    "orden": entero(valores[6]),
                }
            )
        planes.append(
            {
                "hoja": hoja.title,
                "carrera": carrera,
                "anio": anio,
                "filas": filas,
            }
        )
    return planes


# ---------------------------------------------------------------------------
# Codigos de plan: año + títulos intermedios
# ---------------------------------------------------------------------------


def asignar_codigos(
    planes: list[dict[str, object]],
    indice: dict[tuple[str, str], str],
    mapa_planes: dict[str, dict[str, str]],
    alias_carreras: dict[str, str],
    intermedios: dict[str, bool],
) -> list[dict[str, object]]:
    """Numerar P1, P2, ... por año, con anclas del Indice y sufijo de intermedio."""
    por_carrera: dict[str, list[dict[str, object]]] = defaultdict(list)

    for plan in planes:
        carrera_excel = str(plan["carrera"])
        carrera = alias_carreras.get(carrera_excel, carrera_excel)
        plan["carrera_resuelta"] = carrera
        plan["es_titulo_intermedio"] = bool(intermedios.get(plan["hoja"], False))
        plan["titulo_intermedio_de"] = ""
        plan["codigo_indice"] = ""

        if not carrera:
            plan.update(
                codigo_plan="",
                codigo_original="",
                codigo_calculado="",
                origen="OMITIDA",
            )
            continue

        codigo_indice = indice.get((carrera_excel, str(plan["anio"])), "")
        if codigo_indice.casefold() in NO_CODIGO:
            codigo_indice = ""
        plan["codigo_indice"] = codigo_indice
        fila_mapa = mapa_planes.get(plan["hoja"], {})
        plan["codigo_original"] = fila_mapa.get("codigo_original") or codigo_indice or ""
        por_carrera[carrera].append(plan)

    for carrera, lista in por_carrera.items():
        principales = [plan for plan in lista if not plan["es_titulo_intermedio"]]
        if not principales:
            raise SystemExit(f"La carrera {carrera} solo tiene planes de titulo intermedio")

        anios = sorted({entero(plan["anio"]) or 0 for plan in principales})
        ancla: tuple[int, int, str] | None = None
        for posicion, anio in enumerate(anios, 1):
            for plan in principales:
                codigo = plan["codigo_indice"]
                if (entero(plan["anio"]) or 0) != anio or not codigo:
                    continue
                coincidencia = re.fullmatch(r"(\d{3})P(\d+)", codigo, re.IGNORECASE)
                if coincidencia and coincidencia.group(1) == carrera:
                    # Si hay varias anclas, prevalece la del año mas reciente.
                    ancla = (posicion, int(coincidencia.group(2)), codigo)

        offset = (ancla[1] - ancla[0]) if ancla else 0
        codigo_por_anio = {
            anio: f"{carrera}P{posicion + offset}"
            for posicion, anio in enumerate(anios, 1)
        }
        vistos: set[int] = set()
        for plan in principales:
            anio = entero(plan["anio"]) or 0
            if anio in vistos:
                raise SystemExit(
                    f"Hay dos planes no intermedios de {carrera} en {anio}: "
                    f"{plan['hoja']}. Marcá uno como titulo intermedio en {MAPA_INTERMEDIOS.name}."
                )
            vistos.add(anio)
            plan["codigo_calculado"] = codigo_por_anio[anio]
            plan["origen_calculado"] = (
                "INDICE"
                if plan["codigo_indice"] and plan["codigo_indice"] == codigo_por_anio[anio]
                else "ANIO"
            )

        for plan in lista:
            if not plan["es_titulo_intermedio"]:
                continue
            anio = entero(plan["anio"]) or 0
            base = codigo_por_anio.get(anio) or codigo_por_anio[max(codigo_por_anio)]
            plan["titulo_intermedio_de"] = base
            plan["codigo_calculado"] = base + SUFIJO_INTERMEDIO
            plan["origen_calculado"] = "TITULO_INTERMEDIO"

    usados: dict[str, str] = {}
    for plan in planes:
        if not plan["carrera_resuelta"]:
            continue
        calculado = str(plan["codigo_calculado"])
        fila_mapa = mapa_planes.get(plan["hoja"], {})
        codigo_mapa = fila_mapa.get("codigo_plan", "")
        origen_mapa = fila_mapa.get("origen", "")
        editado = (
            origen_mapa == "EDITADO"
            and bool(codigo_mapa)
            and codigo_mapa != plan["codigo_original"]
        ) or (
            bool(codigo_mapa)
            and codigo_mapa != plan["codigo_original"]
            and codigo_mapa != calculado
        )
        if editado:
            codigo, origen = codigo_mapa, "EDITADO"
        else:
            codigo, origen = calculado, str(plan["origen_calculado"])

        if codigo in usados:
            raise SystemExit(
                f"Codigo de plan duplicado {codigo}: {usados[codigo]} y {plan['hoja']}"
            )
        usados[codigo] = str(plan["hoja"])
        plan["codigo_plan"] = codigo
        plan["origen"] = origen
    return planes


# ---------------------------------------------------------------------------
# Resolucion de codigos de materia
# ---------------------------------------------------------------------------


def resolver_codigos(
    planes: list[dict[str, object]],
    mapa_materias: dict[str, dict[str, str]],
) -> tuple[dict[str, str], dict[tuple[str, str], dict[str, object]], dict[str, object]]:
    """Devuelve catalogo de materias, relaciones plan-materia y estadisticas."""
    codigos_por_nombre: dict[str, set[str]] = defaultdict(set)
    for plan in planes:
        for fila in plan["filas"]:
            codigo = codigo_digitos(fila["codigo_excel"])
            if codigo:
                codigos_por_nombre[fila["nombre_normalizado"]].add(codigo)

    for normal, regla in mapa_materias.items():
        codigo = regla.get("codigo_materia", "")
        if regla.get("accion") == "agregar" and codigo:
            codigos_por_nombre[normal].add(codigo.zfill(4))

    catalogo: dict[str, str] = {}
    relaciones: dict[tuple[str, str], dict[str, object]] = {}
    stats: dict[str, object] = {
        "expandidas": [],
        "sinteticas": [],
        "forzadas": [],
        "omitidas": [],
        "duplicados": [],
        "conflictos": [],
        "relaciones_filas": 0,
    }

    for plan in planes:
        codigo_plan = str(plan["codigo_plan"])
        for fila in plan["filas"]:
            normal = str(fila["nombre_normalizado"])
            regla = mapa_materias.get(normal, {})
            accion = regla.get("accion", "")

            if accion == "omitir":
                stats["omitidas"].append((plan["hoja"], fila["fila"], fila["nombre"]))
                continue
            if accion == "forzar" and regla.get("codigo_materia"):
                candidatos = [regla["codigo_materia"].zfill(4)]
                stats["forzadas"].append((plan["hoja"], fila["fila"], candidatos[0]))
            else:
                propio = codigo_digitos(fila["codigo_excel"])
                if propio:
                    candidatos = [propio]
                else:
                    candidatos = sorted(codigos_por_nombre.get(normal, set()))
                    if not candidatos:
                        sintetico = codigo_sintetico(normal)
                        candidatos = [sintetico]
                        codigos_por_nombre[normal].add(sintetico)
                        stats["sinteticas"].append((normal, sintetico, fila["nombre"]))
                    elif len(candidatos) > 1:
                        stats["expandidas"].append(
                            (plan["hoja"], fila["fila"], normal, candidatos)
                        )

            # El nombre ya viene normalizado del Excel; no se toca aqui.
            nombre_materia = str(fila["nombre"])
            for codigo_materia in candidatos:
                if codigo_materia in catalogo and catalogo[codigo_materia] != nombre_materia:
                    stats["conflictos"].append(
                        (codigo_materia, catalogo[codigo_materia], nombre_materia)
                    )
                else:
                    catalogo[codigo_materia] = nombre_materia

                clave = (codigo_plan, codigo_materia)
                datos = {
                    "anio": fila["anio"],
                    "cuatrimestre": fila["cuatrimestre"],
                    "orden": fila["orden"],
                    "requisito": fila["requisito"],
                    "hoja": plan["hoja"],
                    "fila": fila["fila"],
                }
                if clave in relaciones:
                    stats["duplicados"].append(
                        (codigo_plan, codigo_materia, plan["hoja"], fila["fila"])
                    )
                else:
                    relaciones[clave] = datos
                    stats["relaciones_filas"] += 1

    return catalogo, relaciones, stats


# ---------------------------------------------------------------------------
# Generacion de SQL
# ---------------------------------------------------------------------------


def bloque_insert(
    tabla: str,
    columnas: list[str],
    filas: list[list[object]],
    actualizacion: str,
    por_bloque: int = 100,
) -> list[str]:
    lineas: list[str] = []
    for inicio in range(0, len(filas), por_bloque):
        lote = filas[inicio : inicio + por_bloque]
        valores = ",\n".join(
            "(" + ", ".join(sql_str(valor) for valor in fila) + ")" for fila in lote
        )
        lineas.append(
            f"INSERT INTO {tabla} (`" + "`, `".join(columnas) + "`)\nVALUES\n"
            + valores
            + "\nON DUPLICATE KEY UPDATE "
            + actualizacion
            + ";\n"
        )
    return lineas


def generar_sql(
    planes: list[dict[str, object]],
    catalogo: dict[str, str],
    relaciones: dict[tuple[str, str], dict[str, object]],
    observaciones: dict[str, str],
) -> str:
    lineas = [
        "-- Planes de estudio y materias generados desde el Excel NORMALIZADO.",
        f"-- Fuente: {EXCEL.relative_to(PROJECT.parent)}",
        "-- Generado por scripts/generar_planes_estudio_sql.py. Revisar antes de ejecutar.",
        "-- Idempotente: se puede re-ejecutar sin borrar MATERIA ni EXAMEN.",
        "-- Codigos por año: P1, P2, ...; titulos intermedios llevan _TITULO_INTERMEDIO.",
        "",
        "START TRANSACTION;",
        "",
        "-- OPCIONAL: la hoja TUGAU no tiene carrera en CARRERA. Si se quiere cargar,",
        "-- descomentar este INSERT, completar 'TUGAU' en alias_carreras.csv y regenerar.",
        "-- INSERT INTO CARRERA (`codigo_carrera`, `nombre_carrera`, `id_escuela`)",
        "-- SELECT 'TUGAU', 'Tecnicatura Universitaria en Gestion y Administracion de Universidades', id_escuela",
        "-- FROM CARRERA WHERE codigo_carrera = '092';",
        "",
    ]

    filas_planes = [
        [plan["codigo_plan"], plan["carrera_resuelta"]] for plan in planes
    ]
    lineas.append("-- PLAN_ESTUDIOS")
    lineas.extend(
        bloque_insert(
            "PLAN_ESTUDIOS",
            ["codigo_plan", "codigo_carrera"],
            filas_planes,
            "`codigo_carrera` = VALUES(`codigo_carrera`)",
        )
    )

    filas_detalle = [
        [
            plan["codigo_plan"],
            entero(plan["anio"]),
            "HISTORICO",
            "",
            plan["hoja"],
            "",
            "",
            observaciones[plan["codigo_plan"]],
        ]
        for plan in planes
    ]
    lineas.append("-- DETALLE_PLAN_ESTUDIOS")
    lineas.extend(
        bloque_insert(
            "DETALLE_PLAN_ESTUDIOS",
            [
                "codigo_plan",
                "anio",
                "tipo",
                "archivo",
                "nombre_original",
                "hash_archivo",
                "resolucion",
                "observaciones",
            ],
            filas_detalle,
            "`anio` = VALUES(`anio`), `tipo` = VALUES(`tipo`), "
            "`archivo` = VALUES(`archivo`), "
            "`nombre_original` = VALUES(`nombre_original`), "
            "`hash_archivo` = VALUES(`hash_archivo`), "
            "`resolucion` = VALUES(`resolucion`), "
            "`observaciones` = VALUES(`observaciones`)",
        )
    )

    filas_materias = [[codigo, nombre] for codigo, nombre in sorted(catalogo.items())]
    lineas.append("-- MATERIA")
    lineas.extend(
        bloque_insert(
            "MATERIA",
            ["codigo_materia", "nombre_materia"],
            filas_materias,
            "`nombre_materia` = VALUES(`nombre_materia`)",
        )
    )

    filas_relaciones = []
    for (codigo_plan, codigo_materia), datos in sorted(relaciones.items()):
        filas_relaciones.append(
            [
                codigo_plan,
                codigo_materia,
                datos["anio"],
                datos["cuatrimestre"],
                datos["orden"],
                datos["requisito"],
                None,
            ]
        )
    lineas.append("-- PLAN_ESTUDIOS_MATERIA")
    lineas.extend(
        bloque_insert(
            "PLAN_ESTUDIOS_MATERIA",
            [
                "codigo_plan",
                "codigo_materia",
                "anio_materia",
                "cuatrimestre_materia",
                "orden_materia",
                "materia_requisito",
                "id_grupo_optativo",
            ],
            filas_relaciones,
            "`anio_materia` = VALUES(`anio_materia`), "
            "`cuatrimestre_materia` = VALUES(`cuatrimestre_materia`), "
            "`orden_materia` = VALUES(`orden_materia`), "
            "`materia_requisito` = VALUES(`materia_requisito`), "
            "`id_grupo_optativo` = VALUES(`id_grupo_optativo`)",
        )
    )

    lineas.extend(
        [
            "COMMIT;",
            "",
            "-- Verificacion posterior a la carga:",
            "-- SELECT 'PLAN_ESTUDIOS' AS tabla, COUNT(*) FROM PLAN_ESTUDIOS",
            "-- UNION ALL SELECT 'MATERIA', COUNT(*) FROM MATERIA",
            "-- UNION ALL SELECT 'PLAN_ESTUDIOS_MATERIA', COUNT(*) FROM PLAN_ESTUDIOS_MATERIA;",
            "-- SELECT p.codigo_plan FROM PLAN_ESTUDIOS p LEFT JOIN DETALLE_PLAN_ESTUDIOS d",
            "--   ON d.codigo_plan = p.codigo_plan WHERE d.codigo_plan IS NULL;",
            "-- SELECT pm.codigo_plan, pm.codigo_materia FROM PLAN_ESTUDIOS_MATERIA pm",
            "--   LEFT JOIN MATERIA m ON m.codigo_materia = pm.codigo_materia WHERE m.codigo_materia IS NULL;",
            "",
        ]
    )
    return "\n".join(lineas)


def generar_renombrar(planes: list[dict[str, object]]) -> str:
    renombrables = [
        plan
        for plan in planes
        if plan["carrera_resuelta"]
        and plan["codigo_original"]
        and plan["codigo_plan"] != plan["codigo_original"]
    ]
    lineas = [
        "-- Renombrado de planes cargados con codigos anteriores/provisorios.",
        "-- Solo hace falta si ya se habia ejecutado un SQL con los codigos viejos.",
        "-- Editar VIEJO -> NUEVO segun codigos_plan.csv y ejecutar dentro de una transaccion.",
        "-- Las FK de Django no usan ON UPDATE CASCADE: se actualizan primero las tablas hijas.",
        "",
    ]
    if not renombrables:
        lineas.append("-- No hay planes pendientes de renombrar.")
        return "\n".join(lineas) + "\n"

    lineas.append("START TRANSACTION;")
    for plan in renombrables:
        viejo = sql_str(plan["codigo_original"])
        nuevo = sql_str(plan["codigo_plan"])
        nota = " (titulo intermedio)" if plan["es_titulo_intermedio"] else ""
        lineas.extend(
            [
                "",
                f"-- {plan['hoja']}: {plan['codigo_original']} -> {plan['codigo_plan']}{nota}",
                f"UPDATE CARRERA SET `plan_vigente` = {nuevo} WHERE `plan_vigente` = {viejo};",
                f"UPDATE DETALLE_PLAN_ESTUDIOS SET `codigo_plan` = {nuevo} WHERE `codigo_plan` = {viejo};",
                f"UPDATE GRUPO_OPTATIVO SET `codigo_plan` = {nuevo} WHERE `codigo_plan` = {viejo};",
                f"UPDATE PLAN_ESTUDIOS_GRUPO_OPTATIVO SET `codigo_plan` = {nuevo} WHERE `codigo_plan` = {viejo};",
                f"UPDATE PLAN_ESTUDIOS_MATERIA SET `codigo_plan` = {nuevo} WHERE `codigo_plan` = {viejo};",
                f"UPDATE PLAN_ESTUDIOS SET `codigo_plan` = {nuevo} WHERE `codigo_plan` = {viejo};",
            ]
        )
    lineas.extend(["", "COMMIT;", ""])
    return "\n".join(lineas)


# ---------------------------------------------------------------------------
# Informe de carga
# ---------------------------------------------------------------------------


def escribir_informe_carga(
    planes: list[dict[str, object]],
    catalogo: dict[str, str],
    relaciones: dict[tuple[str, str], dict[str, object]],
    stats: dict[str, object],
) -> None:
    incluidos = [plan for plan in planes if plan["carrera_resuelta"]]
    sin_carrera = [plan for plan in planes if not plan["carrera_resuelta"]]
    intermedios = [plan for plan in incluidos if plan["es_titulo_intermedio"]]
    editados = [plan for plan in incluidos if plan["origen"] == "EDITADO"]

    lineas = [
        "# Informe de carga de planes y materias",
        "",
        "Generado desde el Excel normalizado por `scripts/generar_planes_estudio_sql.py`.",
        "",
        f"- Hojas de plan: {len(planes)}",
        f"- Planes incluidos en el SQL: {len(incluidos)}",
        f"- Planes de titulo intermedio: {len(intermedios)}",
        f"- Planes con codigo editado a mano: {len(editados)}",
        f"- Planes omitidos por carrera sin resolver: {len(sin_carrera)}",
        f"- Materias en el catalogo: {len(catalogo)}",
        f"- Relaciones plan-materia: {len(relaciones)}",
        f"- Filas con codigos expandidos: {len(stats['expandidas'])}",
        f"- Nombres con codigo sintetico: {len(stats['sinteticas'])}",
        f"- Filas duplicadas dentro de un plan (se conservo la primera): {len(stats['duplicados'])}",
        "",
        "## Codigos de plan por año",
        "",
        "Numeracion `P1`, `P2`, ... por carrera. Las anclas del Indice corren la "
        "numeracion cuando el plan mas antiguo del Excel no es el P1. Los titulos "
        "intermedios comparten el codigo base y agregan " + SUFIJO_INTERMEDIO + ".",
        "",
        "| Hoja | Carrera | Anio | Codigo | Codigo anterior | Origen |",
        "|---|---|---:|---|---|---|",
    ]
    for plan in sorted(
        incluidos,
        key=lambda item: (str(item["carrera_resuelta"]), entero(item["anio"]) or 0, str(item["hoja"])),
    ):
        nota = (
            f" (de {plan['titulo_intermedio_de']})"
            if plan["es_titulo_intermedio"]
            else ""
        )
        lineas.append(
            f"| {plan['hoja']} | {plan['carrera_resuelta']} | {plan['anio']} | "
            f"{plan['codigo_plan']} | {plan['codigo_original'] or '-'} | "
            f"{plan['origen']}{nota} |"
        )

    lineas.extend(
        [
            "",
            "## Titulos intermedios",
            "",
            "| Hoja | Codigo | Comparte plan con |",
            "|---|---|---|",
        ]
    )
    for plan in intermedios:
        lineas.append(
            f"| {plan['hoja']} | {plan['codigo_plan']} | {plan['titulo_intermedio_de']} |"
        )

    lineas.extend(
        [
            "",
            "## Planes omitidos (carrera no encontrada en CARRERA)",
            "",
            "| Hoja | Carrera del Excel | Accion sugerida |",
            "|---|---|---|",
        ]
    )
    for plan in sin_carrera:
        lineas.append(
            f"| {plan['hoja']} | {plan['carrera']} | Descomentar el INSERT opcional en "
            "`planes_estudio.sql` y completar `alias_carreras.csv` |"
        )

    lineas.extend(
        [
            "",
            "## Materias con varios codigos (una instancia por codigo)",
            "",
            "| Hoja | Fila | Nombre normalizado | Codigos |",
            "|---|---:|---|---|",
        ]
    )
    for hoja, fila, normal, codigos in stats["expandidas"]:
        lineas.append(f"| {hoja} | {fila} | {normal} | {', '.join(codigos)} |")

    lineas.extend(
        [
            "",
            "## Codigos sinteticos generados",
            "",
            "| Nombre normalizado | Codigo | Nombre normalizado en Excel |",
            "|---|---|---|",
        ]
    )
    for normal, codigo, nombre in stats["sinteticas"][:200]:
        lineas.append(f"| {normal} | {codigo} | {nombre} |")

    if stats["conflictos"]:
        lineas.extend(["", "## Conflictos de codigo con distinto nombre", ""])
        for codigo, uno, dos in stats["conflictos"]:
            lineas.append(f"- `{codigo}`: `{uno}` vs `{dos}`")

    lineas.append("")
    ARCHIVO_INFORME_CARGA.write_text("\n".join(lineas), encoding="utf-8")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> None:
    if not EXCEL.exists():
        raise SystemExit(
            f"No se encontro el Excel normalizado: {EXCEL}\n"
            "Ejecutar primero: python scripts/normalizar_planes_estudio.py"
        )

    mapa_planes, alias_carreras, mapa_materias, intermedios = preparar_mapas()
    libro = openpyxl.load_workbook(EXCEL, read_only=True, data_only=True)
    indice = leer_indice(libro)
    planes = leer_planes(libro)
    libro.close()

    planes = asignar_codigos(planes, indice, mapa_planes, alias_carreras, intermedios)
    incluidos = [plan for plan in planes if plan["carrera_resuelta"]]

    mapa_nuevo = [
        {
            "hoja": str(plan["hoja"]),
            "carrera": str(plan["carrera"]),
            "anio": str(plan["anio"]),
            "codigo_plan": str(plan["codigo_plan"]),
            "codigo_original": str(plan["codigo_original"]),
            "origen": str(plan["origen"]),
        }
        for plan in planes
        if plan["carrera_resuelta"]
    ]
    escribir_csv(MAPA_PLANES, COLUMNAS_PLANES, mapa_nuevo)

    catalogo, relaciones, stats = resolver_codigos(incluidos, mapa_materias)

    observaciones = {}
    for plan in incluidos:
        detalle = (
            f"Cargado desde el Excel normalizado; hoja: {plan['hoja']}; "
            f"carrera Excel: {plan['carrera']}; codigo: {plan['origen']}."
        )
        if plan["es_titulo_intermedio"]:
            detalle += (
                f" Titulo intermedio: comparte el plan {plan['titulo_intermedio_de']} "
                f"y se identifica con el sufijo {SUFIJO_INTERMEDIO}."
            )
        observaciones[str(plan["codigo_plan"])] = detalle

    ARCHIVO_SQL.write_text(
        generar_sql(incluidos, catalogo, relaciones, observaciones), encoding="utf-8"
    )
    ARCHIVO_RENOMBRAR.write_text(generar_renombrar(planes), encoding="utf-8")
    escribir_informe_carga(planes, catalogo, relaciones, stats)

    print(f"Excel normalizado: {EXCEL.name}")
    print(f"Planes incluidos: {len(incluidos)} de {len(planes)}")
    print(f"Titulos intermedios: {sum(1 for p in incluidos if p['es_titulo_intermedio'])}")
    print(f"Codigos editados a mano: {sum(1 for p in incluidos if p['origen'] == 'EDITADO')}")
    print(f"Materias: {len(catalogo)} | Relaciones plan-materia: {len(relaciones)}")
    print(f"Filas expandidas por multi-codigo: {len(stats['expandidas'])}")
    print(f"Codigos sinteticos: {len(stats['sinteticas'])}")
    print(f"SQL: {ARCHIVO_SQL}")
    print(f"Informe: {ARCHIVO_INFORME_CARGA}")


if __name__ == "__main__":
    main()

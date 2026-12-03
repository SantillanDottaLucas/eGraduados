"""
Genera los scripts SQL de carga de datos oficiales para una base VACÍA.

Salidas
-------
- scripts/actualizacion_datosbase_oficial.sql
    Escuelas, carreras con escuela (las 27 de gestion_academica.sql más
    069-TI, 093-TI y TUGAU), todas las materias oficiales, los planes y
    relaciones oficiales resolubles y los tres planes de título intermedio /
    TUGAU tomados del Excel de B-Código.

- scripts/actualizacion_datosbase_carreras_sin_escuela.sql
    Las 36 carreras de datosBase que no tienen id_escuela conocido, con sus
    planes, materias y relaciones. Es una plantilla: hay que completar los
    NULL de id_escuela antes de ejecutarla.

Fuentes
-------
- A-Documentacion/C-Construccion/datosBase/{carreras,materias,planes,planes_materias}.xlsx
- B-Codigo/scripts/gestion_academica.sql (13 escuelas y 30 carreras)
- B-Codigo/eGraduados_Construccion_PlanesEstudio.xlsx (069-TI, 093-TI, TUGAU)

Uso
---
    python scripts/generar_actualizacion_datosbase_oficial.py

Las materias se identifican siempre por `codigo_materia`. Las diferencias de
acentos, mayúsculas o tipeo en el nombre no crean materias nuevas.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import openpyxl

BASE = Path(__file__).resolve().parent
PROJECT = BASE.parent
DATOS_BASE = PROJECT.parent / "A-Documentacion" / "C-Construccion" / "datosBase"
EXCEL_PLANES = PROJECT / "eGraduados_Construccion_PlanesEstudio.xlsx"
GESTION = BASE / "gestion_academica.sql"
OUT_PRINCIPAL = BASE / "actualizacion_datosbase_oficial.sql"
OUT_SIN_ESCUELA = BASE / "actualizacion_datosbase_carreras_sin_escuela.sql"

# Nombres definitivos de las tres carreras que no vienen en datosBase.
NOMBRES_ESPECIALES = {
    "069-TI": "Técnico Universitario en Análisis Químico",
    "093-TI": "Enfermero Universitario",
    "TUGAU": "Tecnicatura Universitaria en Gestión y Administración de Universidades",
}

# Mapa explícito hoja del Excel -> carrera/plan destino.
# Los códigos de plan se mantienen iguales a los de planes_estudio.sql.
HOJAS = {
    "069- Tec Anal Quim 2023": {
        "carrera": "069-TI",
        "plan": "069P2_TITULO_INTERMEDIO",
        "anio": 2023,
        "nota": (
            "Título intermedio de 069; hoja: 069- Tec Anal Quim 2023. "
            "Plan vigente de 069-TI."
        ),
    },
    "093 - Enfermero 2017": {
        "carrera": "093-TI",
        "plan": "093P1_TITULO_INTERMEDIO",
        "anio": 2017,
        "nota": (
            "Título intermedio de 093; hoja: 093 - Enfermero 2017. "
            "Plan vigente de 093-TI."
        ),
    },
    "TUGAU 2014": {
        "carrera": "TUGAU",
        "plan": "TUGAUP1",
        "anio": 2014,
        "nota": (
            "Hoja: TUGAU 2014. El encabezado del Excel dice 2005; el índice "
            "y el nombre de la hoja dicen 2014, por lo que se usa 2014."
        ),
    },
}

# Correcciones de tipeo de alta confianza. La clave se compara sin acentos,
# sin distinción de mayúsculas y con espacios colapsados.
CORRECCIONES_NOMBRES = {
    "Taller Introducción al Uso de Aualas Virtuales": (
        "Taller Introducción al Uso de Aulas Virtuales"
    ),
    "Ética y Deontolgía I": "Ética y Deontología I",
}

# Conteos esperados de las fuentes. Si cambian, el generador se detiene para
# evitar generar una carga incompleta sin avisar.
ESCUELAS_ESPERADAS = 13
CARRERAS_PRINCIPALES_ESPERADAS = 30
CARRERAS_SIN_ESCUELA_ESPERADAS = 36
MATERIAS_ESPERADAS = 1709
PLANES_ESPERADOS = 134
RELACIONES_UNICAS_ESPERADAS = 4595
RELACIONES_DESCARTADAS_ESPERADAS = 1552
LONGITUD_MAXIMA_NOMBRE_MATERIA = 255


def texto(valor: object) -> str:
    """Convierte a texto, recorta y colapsa espacios internos."""
    if valor is None:
        return ""
    return " ".join(str(valor).strip().split())


def normalizar(valor: object) -> str:
    """Clave sin acentos, sin mayúsculas y con espacios colapsados."""
    t = unicodedata.normalize("NFKD", texto(valor))
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", t).strip().casefold()


CORRECCIONES_POR_CLAVE = {
    normalizar(original): corregido
    for original, corregido in CORRECCIONES_NOMBRES.items()
}


def corregir_nombre(nombre: str) -> str:
    return (
        CORRECCIONES_NOMBRES.get(nombre)
        or CORRECCIONES_POR_CLAVE.get(normalizar(nombre))
        or nombre
    )


def sql(valor: object) -> str:
    if valor is None:
        return "NULL"
    if isinstance(valor, bool):
        return "1" if valor else "0"
    if isinstance(valor, int):
        return str(valor)
    return "'" + str(valor).replace("\\", "\\\\").replace("'", "''") + "'"


def fila_sql(valores: tuple[object, ...]) -> str:
    return "(" + ", ".join(sql(valor) for valor in valores) + ")"


def bloque_insert(
    tabla: str,
    columnas: list[str],
    filas: list[tuple],
    on_duplicate: str | None = None,
) -> str:
    columnas_sql = ", ".join(f"`{columna}`" for columna in columnas)
    valores_sql = ",\n".join(fila_sql(fila) for fila in filas)
    sentencia = f"INSERT INTO `{tabla}` ({columnas_sql}) VALUES\n{valores_sql}"
    if on_duplicate:
        sentencia += f"\nON DUPLICATE KEY UPDATE {on_duplicate}"
    return sentencia + ";"


def desescapar(valor: str) -> str:
    return valor.replace("''", "'")


def extraer_bloque_insert(contenido: str, tabla: str) -> str:
    patron = re.compile(
        rf"INSERT\s+INTO\s+`?{re.escape(tabla)}`?\s*[^;]*?VALUES(.*?);",
        re.IGNORECASE | re.DOTALL,
    )
    coincidencia = patron.search(contenido)
    if not coincidencia:
        raise SystemExit(f"No se encontró el INSERT de {tabla} en {GESTION}.")
    return coincidencia.group(1)


def leer_gestion_academica() -> tuple[
    list[tuple[int, str]], list[tuple[str, str, int]]
]:
    """Lee las 13 escuelas y las 30 carreras semilla desde gestion_academica.sql."""
    if not GESTION.exists():
        raise SystemExit(f"No se encontró {GESTION}.")

    contenido = GESTION.read_text(encoding="utf-8")

    escuelas = [
        (int(m.group(1)), desescapar(m.group(2)))
        for m in re.finditer(
            r"\(\s*(\d+)\s*,\s*'((?:[^']|'')*)'\s*\)",
            extraer_bloque_insert(contenido, "ESCUELA"),
        )
    ]
    carreras = [
        (desescapar(m.group(1)), desescapar(m.group(2)), int(m.group(3)))
        for m in re.finditer(
            r"\(\s*'((?:[^']|'')*)'\s*,\s*'((?:[^']|'')*)'\s*,\s*(\d+)\s*\)",
            extraer_bloque_insert(contenido, "CARRERA"),
        )
    ]

    if len(escuelas) != ESCUELAS_ESPERADAS:
        raise SystemExit(
            f"Se esperaban {ESCUELAS_ESPERADAS} escuelas en {GESTION} "
            f"y se encontraron {len(escuelas)}."
        )
    if sorted(codigo for codigo, _ in escuelas) != list(
        range(1, ESCUELAS_ESPERADAS + 1)
    ):
        raise SystemExit("Los id_escuela de gestion_academica.sql no son 1..13.")
    if len(carreras) != CARRERAS_PRINCIPALES_ESPERADAS:
        raise SystemExit(
            f"Se esperaban {CARRERAS_PRINCIPALES_ESPERADAS} carreras en "
            f"{GESTION} y se encontraron {len(carreras)}."
        )

    return escuelas, carreras


def leer_filas(ruta: Path) -> list[tuple[object, ...]]:
    if not ruta.exists():
        raise SystemExit(f"No se encontró el archivo: {ruta}")
    libro = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    hoja = libro.worksheets[0]
    filas = [
        tuple(fila)
        for fila in hoja.iter_rows(min_row=2, values_only=True)
        if fila[0] is not None
    ]
    libro.close()
    return filas


def leer_materias() -> dict[str, str]:
    materias = {
        texto(fila[0]): corregir_nombre(texto(fila[1]))
        for fila in leer_filas(DATOS_BASE / "materias.xlsx")
    }
    if len(materias) != MATERIAS_ESPERADAS:
        raise SystemExit(
            f"Se esperaban {MATERIAS_ESPERADAS} materias y se encontraron "
            f"{len(materias)}."
        )
    return materias


def leer_planes() -> dict[str, tuple[str, str]]:
    """Devuelve codigo_plan -> (codigo_carrera, estado)."""
    planes: dict[str, tuple[str, str]] = {}
    for fila in leer_filas(DATOS_BASE / "planes.xlsx"):
        carrera = texto(fila[0])
        plan = texto(fila[1])
        estado = texto(fila[4]).upper()
        if not carrera or not plan:
            raise SystemExit(f"Plan incompleto en planes.xlsx: {fila!r}.")
        if plan in planes:
            raise SystemExit(f"Plan duplicado en planes.xlsx: {plan!r}.")
        planes[plan] = (carrera, estado)

    if len(planes) != PLANES_ESPERADOS:
        raise SystemExit(
            f"Se esperaban {PLANES_ESPERADOS} planes y se encontraron "
            f"{len(planes)}."
        )
    return planes


def leer_relaciones(
    materias: dict[str, str],
    planes: dict[str, tuple[str, str]],
    carreras: dict[str, str],
) -> list[tuple[str, str, str]]:
    """Lee y deduplica por (plan, materia), conservando la primera aparición."""
    relaciones: list[tuple[str, str, str]] = []
    vistas: set[tuple[str, str]] = set()
    descartadas = 0

    for fila in leer_filas(DATOS_BASE / "planes_materias.xlsx"):
        carrera = texto(fila[0])
        plan = texto(fila[1])
        materia = texto(fila[2])
        periodo = texto(fila[3])

        if carrera not in carreras:
            raise SystemExit(
                f"planes_materias.xlsx referencia una carrera inexistente: "
                f"{carrera!r}."
            )
        if plan not in planes:
            raise SystemExit(
                f"planes_materias.xlsx referencia un plan inexistente: {plan!r}."
            )
        if planes[plan][0] != carrera:
            raise SystemExit(
                f"El plan {plan!r} pertenece a {planes[plan][0]!r}, no a "
                f"{carrera!r}."
            )
        if materia not in materias:
            raise SystemExit(
                f"planes_materias.xlsx referencia una materia inexistente: "
                f"{materia!r}."
            )

        clave = (plan, materia)
        if clave in vistas:
            descartadas += 1
            continue
        vistas.add(clave)
        relaciones.append((plan, materia, periodo))

    if len(relaciones) != RELACIONES_UNICAS_ESPERADAS:
        raise SystemExit(
            f"Se esperaban {RELACIONES_UNICAS_ESPERADAS} relaciones únicas y "
            f"se encontraron {len(relaciones)}."
        )
    if descartadas != RELACIONES_DESCARTADAS_ESPERADAS:
        raise SystemExit(
            f"Se esperaban {RELACIONES_DESCARTADAS_ESPERADAS} relaciones "
            f"duplicadas y se encontraron {descartadas}."
        )

    return relaciones


def mapa_cuatrimestre(periodo: str) -> str | None:
    clave = normalizar(periodo)
    if not clave:
        return None
    if re.match(r"^1(\D|$)", clave):
        return "1er"
    if re.match(r"^2(\D|$)", clave):
        return "2do"
    if clave in {"a", "anual"}:
        return "A"
    raise SystemExit(f"Periodo de dictado desconocido: {periodo!r}.")


def entero(valor: object, campo: str, hoja: str) -> int:
    valor_texto = texto(valor)
    if not valor_texto:
        raise SystemExit(f"Falta {campo} en la hoja {hoja!r}.")
    try:
        return int(float(valor_texto))
    except ValueError as error:
        raise SystemExit(
            f"{campo} inválido en la hoja {hoja!r}: {valor_texto!r}."
        ) from error


def mapa_requisito(valor: object) -> int:
    return int(texto(valor).upper() in {"S", "SI", "SÍ", "1", "TRUE", "Y"})


def leer_plan_excel(hoja) -> list[dict[str, object]]:
    """Lee las materias de una hoja de plan del Excel de B-Código."""
    filas: list[dict[str, object]] = []
    for numero, fila in enumerate(
        hoja.iter_rows(min_row=3, values_only=True), start=3
    ):
        valores = list(fila) + [None] * 7
        _, anio, cuatrimestre, codigo, nombre, requisito, orden = valores[:7]
        codigo = texto(codigo)
        nombre = corregir_nombre(texto(nombre))

        # Las hojas pueden traer filas vacías al final.
        if not codigo and not nombre:
            continue
        if not codigo or not nombre:
            raise SystemExit(
                f"Fila {numero} incompleta en la hoja {hoja.title!r}: "
                f"codigo={codigo!r}, nombre={nombre!r}."
            )

        periodo = mapa_cuatrimestre(texto(cuatrimestre))
        if periodo is None:
            raise SystemExit(
                f"Fila {numero} sin cuatrimestre en la hoja {hoja.title!r}."
            )

        filas.append(
            {
                "codigo": codigo,
                "nombre": nombre,
                "anio": entero(anio, "Año", hoja.title),
                "cuatrimestre": periodo,
                "orden": entero(orden, "Orden", hoja.title),
                "requisito": mapa_requisito(requisito),
            }
        )
    return filas


def leer_planes_especiales(
    materias: dict[str, str],
    planes_oficiales: dict[str, tuple[str, str]],
) -> tuple[
    list[tuple[str, str, int, str, str]],
    list[tuple[str, str, int, str, int, int]],
]:
    """Lee 069-TI, 093-TI y TUGAU desde el Excel de B-Código."""
    if not EXCEL_PLANES.exists():
        raise SystemExit(f"No se encontró el Excel: {EXCEL_PLANES}")

    libro = openpyxl.load_workbook(EXCEL_PLANES, read_only=True, data_only=True)
    faltantes = [hoja for hoja in HOJAS if hoja not in libro.sheetnames]
    if faltantes:
        libro.close()
        raise SystemExit(f"Faltan hojas en el Excel: {faltantes}")

    planes: list[tuple[str, str, int, str, str]] = []
    relaciones: list[tuple[str, str, int, str, int, int]] = []

    for nombre_hoja, meta in HOJAS.items():
        filas = leer_plan_excel(libro[nombre_hoja])
        if not filas:
            libro.close()
            raise SystemExit(f"La hoja {nombre_hoja!r} no tiene materias.")

        plan = str(meta["plan"])
        carrera = str(meta["carrera"])
        if plan in planes_oficiales:
            libro.close()
            raise SystemExit(
                f"El plan {plan!r} ya existe en los datos oficiales."
            )

        planes.append(
            (
                plan,
                carrera,
                int(meta["anio"]),
                nombre_hoja,
                str(meta["nota"]),
            )
        )

        for fila in filas:
            codigo = str(fila["codigo"])
            nombre = str(fila["nombre"])
            if codigo not in materias:
                materias[codigo] = nombre
            elif normalizar(materias[codigo]) != normalizar(nombre):
                libro.close()
                raise SystemExit(
                    f"El código {codigo} aparece con nombres incompatibles: "
                    f"{materias[codigo]!r} y {nombre!r}."
                )

            relaciones.append(
                (
                    plan,
                    codigo,
                    int(fila["anio"]),
                    str(fila["cuatrimestre"]),
                    int(fila["orden"]),
                    int(fila["requisito"]),
                )
            )

    libro.close()

    duplicadas = [
        clave
        for clave, cantidad in Counter(
            (plan, materia) for plan, materia, *_ in relaciones
        ).items()
        if cantidad > 1
    ]
    if duplicadas:
        raise SystemExit(f"Relaciones especiales duplicadas: {duplicadas}")

    return planes, relaciones


def vigentes_por_carrera(
    planes: dict[str, tuple[str, str]], carreras: set[str]
) -> dict[str, str]:
    """Devuelve la carrera -> plan vigente cuando hay exactamente un estado V."""
    por_carrera: dict[str, list[str]] = defaultdict(list)
    for plan, (carrera, estado) in planes.items():
        if carrera in carreras and estado == "V":
            por_carrera[carrera].append(plan)

    conflictos = {
        carrera: sorted(planes_v)
        for carrera, planes_v in por_carrera.items()
        if len(planes_v) > 1
    }
    if conflictos:
        print(
            "AVISO: carreras con más de un plan estado V; se deja "
            f"plan_vigente en NULL: {conflictos}"
        )

    return {
        carrera: planes_v[0]
        for carrera, planes_v in por_carrera.items()
        if len(planes_v) == 1
    }


def seccion(lineas: list[str], titulo: str) -> None:
    lineas.append("-- -------------------------------------------------------------")
    lineas.append(f"-- {titulo}")
    lineas.append("-- -------------------------------------------------------------")


def generar_principal(
    escuelas: list[tuple[int, str]],
    carreras: list[tuple[str, str, int]],
    materias: dict[str, str],
    planes_oficiales: dict[str, tuple[str, str]],
    relaciones_oficiales: list[tuple[str, str, str]],
    planes_especiales: list[tuple[str, str, int, str, str]],
    relaciones_especiales: list[tuple[str, str, int, str, int, int]],
    vi_gentes: dict[str, str],
) -> None:
    carreras_principales = {codigo for codigo, _, _ in carreras}
    planes_principales = sorted(
        (plan, carrera, estado)
        for plan, (carrera, estado) in planes_oficiales.items()
        if carrera in carreras_principales
    )
    relaciones_principales = [
        (plan, materia, mapa_cuatrimestre(periodo))
        for plan, materia, periodo in relaciones_oficiales
        if planes_oficiales[plan][0] in carreras_principales
    ]

    lineas: list[str] = []
    agregar = lineas.append
    agregar("-- =============================================================")
    agregar("-- Carga oficial para base VACÍA")
    agregar("-- Generado por scripts/generar_actualizacion_datosbase_oficial.py")
    agregar(f"-- Generado: {date.today().isoformat()}")
    agregar("-- Fuentes: datosBase/{carreras,materias,planes,planes_materias}.xlsx")
    agregar("--          scripts/gestion_academica.sql")
    agregar("--          eGraduados_Construccion_PlanesEstudio.xlsx")
    agregar("-- Ejecutar una sola vez sobre una base vacía.")
    agregar("-- =============================================================")
    agregar("SET NAMES utf8mb4;")
    agregar("")
    agregar("-- El nombre oficial más largo de MATERIA tiene 208 caracteres.")
    agregar("-- Se amplía la columna para no truncar datos.")
    agregar("ALTER TABLE `MATERIA` MODIFY `nombre_materia` VARCHAR(255) NOT NULL;")
    agregar("")
    agregar("START TRANSACTION;")
    agregar("")

    seccion(lineas, "1) Escuelas")
    agregar(bloque_insert("ESCUELA", ["id_escuela", "nombre_escuela"], escuelas))
    agregar("")

    seccion(lineas, "2) Carreras con escuela (27 primordiales + 069-TI, 093-TI, TUGAU)")
    agregar(
        bloque_insert(
            "CARRERA",
            ["codigo_carrera", "nombre_carrera", "id_escuela"],
            carreras,
        )
    )
    agregar("")

    seccion(lineas, "3) Planes de estudio oficiales")
    agregar(
        bloque_insert(
            "PLAN_ESTUDIOS",
            ["codigo_plan", "codigo_carrera"],
            [(plan, carrera) for plan, carrera, _ in planes_principales],
        )
    )
    agregar("")

    seccion(lineas, "4) Planes de estudio de 069-TI, 093-TI y TUGAU")
    agregar(
        bloque_insert(
            "PLAN_ESTUDIOS",
            ["codigo_plan", "codigo_carrera"],
            [(plan, carrera) for plan, carrera, _, _, _ in planes_especiales],
        )
    )
    agregar("")

    seccion(lineas, "5) Detalle de los planes oficiales")
    agregar(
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
            [
                (
                    plan,
                    None,
                    "VIGENTE" if estado == "V" else "HISTORICO",
                    None,
                    "",
                    "",
                    "",
                    f"estado_oficial={estado}",
                )
                for plan, _, estado in planes_principales
            ],
        )
    )
    agregar("")

    seccion(lineas, "6) Detalle de los planes de 069-TI, 093-TI y TUGAU")
    agregar(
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
            [
                (plan, anio, "VIGENTE", None, nombre_hoja, "", "", nota)
                for plan, _, anio, nombre_hoja, nota in planes_especiales
            ],
        )
    )
    agregar("")

    seccion(lineas, "7) Materias oficiales completas")
    agregar(
        bloque_insert(
            "MATERIA",
            ["codigo_materia", "nombre_materia"],
            sorted(materias.items()),
        )
    )
    agregar("")

    seccion(lineas, "8) Relaciones plan-materia oficiales")
    agregar(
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
            [
                (plan, materia, None, cuatrimestre, None, 0, None)
                for plan, materia, cuatrimestre in relaciones_principales
            ],
        )
    )
    agregar("")

    seccion(lineas, "9) Relaciones plan-materia de 069-TI, 093-TI y TUGAU")
    agregar(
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
            [
                (plan, materia, anio, cuatrimestre, orden, requisito, None)
                for plan, materia, anio, cuatrimestre, orden, requisito
                in relaciones_especiales
            ],
        )
    )
    agregar("")

    seccion(lineas, "10) Plan vigente por carrera")
    for carrera, plan in sorted(vi_gentes.items()):
        agregar(
            f"UPDATE `CARRERA` SET `plan_vigente` = {sql(plan)} "
            f"WHERE `codigo_carrera` = {sql(carrera)};"
        )
    agregar("")

    seccion(lineas, "11) Verificación final")
    agregar(
        "SELECT 'ESCUELA' AS tabla, COUNT(*) AS filas FROM `ESCUELA`\n"
        "UNION ALL SELECT 'CARRERA', COUNT(*) FROM `CARRERA`\n"
        "UNION ALL SELECT 'PLAN_ESTUDIOS', COUNT(*) FROM `PLAN_ESTUDIOS`\n"
        "UNION ALL SELECT 'DETALLE_PLAN_ESTUDIOS', COUNT(*) FROM `DETALLE_PLAN_ESTUDIOS`\n"
        "UNION ALL SELECT 'MATERIA', COUNT(*) FROM `MATERIA`\n"
        "UNION ALL SELECT 'PLAN_ESTUDIOS_MATERIA', COUNT(*) FROM `PLAN_ESTUDIOS_MATERIA`;"
    )
    agregar("")
    agregar(
        "SELECT 'planes_sin_carrera' AS control, COUNT(*) AS filas\n"
        "FROM `PLAN_ESTUDIOS` p\n"
        "LEFT JOIN `CARRERA` c ON c.codigo_carrera = p.codigo_carrera\n"
        "WHERE c.codigo_carrera IS NULL\n"
        "UNION ALL\n"
        "SELECT 'relaciones_sin_plan', COUNT(*)\n"
        "FROM `PLAN_ESTUDIOS_MATERIA` pm\n"
        "LEFT JOIN `PLAN_ESTUDIOS` p ON p.codigo_plan = pm.codigo_plan\n"
        "WHERE p.codigo_plan IS NULL\n"
        "UNION ALL\n"
        "SELECT 'relaciones_sin_materia', COUNT(*)\n"
        "FROM `PLAN_ESTUDIOS_MATERIA` pm\n"
        "LEFT JOIN `MATERIA` m ON m.codigo_materia = pm.codigo_materia\n"
        "WHERE m.codigo_materia IS NULL\n"
        "UNION ALL\n"
        "SELECT 'relaciones_duplicadas', COUNT(*)\n"
        "FROM (\n"
        "  SELECT codigo_plan, codigo_materia\n"
        "  FROM `PLAN_ESTUDIOS_MATERIA`\n"
        "  GROUP BY codigo_plan, codigo_materia\n"
        "  HAVING COUNT(*) > 1\n"
        ") d;"
    )
    agregar("")
    agregar(
        "SELECT c.codigo_carrera, c.plan_vigente\n"
        "FROM `CARRERA` c\n"
        "WHERE c.plan_vigente IS NOT NULL\n"
        "ORDER BY c.codigo_carrera;"
    )
    agregar("")
    agregar("COMMIT;")
    agregar("")

    OUT_PRINCIPAL.write_text("\n".join(lineas), encoding="utf-8", newline="\n")


def generar_sin_escuela(
    carreras: list[tuple[str, str]],
    materias: dict[str, str],
    planes_oficiales: dict[str, tuple[str, str]],
    relaciones_oficiales: list[tuple[str, str, str]],
    vi_gentes: dict[str, str],
) -> None:
    carreras_sin_escuela = {codigo for codigo, _ in carreras}
    planes_sin_escuela = sorted(
        (plan, carrera, estado)
        for plan, (carrera, estado) in planes_oficiales.items()
        if carrera in carreras_sin_escuela
    )
    relaciones_sin_escuela = [
        (plan, materia, mapa_cuatrimestre(periodo))
        for plan, materia, periodo in relaciones_oficiales
        if planes_oficiales[plan][0] in carreras_sin_escuela
    ]
    materias_usadas = sorted({materia for _, materia, _ in relaciones_sin_escuela})

    lineas: list[str] = []
    agregar = lineas.append
    agregar("-- =============================================================")
    agregar("-- Carreras de datosBase SIN ESCUELA ASIGNADA")
    agregar("-- Generado por scripts/generar_actualizacion_datosbase_oficial.py")
    agregar(f"-- Generado: {date.today().isoformat()}")
    agregar("--")
    agregar("-- ⚠️  ESTE SCRIPT NO ES EJECUTABLE TAL CUAL.")
    agregar("-- 1) Completar cada NULL de id_escuela con un id de 1 a 13.")
    agregar("-- 2) Ejecutarlo DESPUÉS de actualizacion_datosbase_oficial.sql.")
    agregar("--")
    agregar("-- Escuelas disponibles:")
    agregar("--   1 = Escuela de Ingeniería y Prevención de Riesgos")
    agregar("--   2 = Escuela de Sistemas e Informática")
    agregar("--   3 = Escuela de Administración y Economía")
    agregar("--   4 = Escuela de Ciencias Básicas y Exactas")
    agregar("--   5 = Escuela de Comunicación")
    agregar("--   6 = Escuela de Enfermería")
    agregar("--   7 = Escuela de Geografía, Ordenamiento Territorial y Geoinformación")
    agregar("--   8 = Escuela de Historia")
    agregar("--   9 = Escuela de Letras")
    agregar("--  10 = Escuela de Psicopedagogía")
    agregar("--  11 = Escuela de Recursos Naturales")
    agregar("--  12 = Escuela de Trabajo Social")
    agregar("--  13 = Escuela de Turismo")
    agregar("-- =============================================================")
    agregar("SET NAMES utf8mb4;")
    agregar("")
    agregar("-- El nombre oficial más largo de MATERIA tiene 208 caracteres.")
    agregar("-- Se amplía la columna para no truncar datos.")
    agregar("ALTER TABLE `MATERIA` MODIFY `nombre_materia` VARCHAR(255) NOT NULL;")
    agregar("")
    agregar("START TRANSACTION;")
    agregar("")

    seccion(lineas, "1) Carreras sin escuela (COMPLETAR id_escuela)")
    agregar("-- Checklist:")
    for codigo, nombre in carreras:
        agregar(f"--   {codigo}: {nombre} -> id_escuela: ____")
    agregar("")
    agregar(
        bloque_insert(
            "CARRERA",
            ["codigo_carrera", "nombre_carrera", "id_escuela"],
            [
                (codigo, nombre, None)
                for codigo, nombre in carreras
            ],
        ).replace(
            "NULL",
            "NULL /* AQUÍ FALTA LA ESCUELA: completar 1..13 */",
        )
    )
    agregar("")

    seccion(lineas, "2) Planes de estudio")
    agregar(
        bloque_insert(
            "PLAN_ESTUDIOS",
            ["codigo_plan", "codigo_carrera"],
            [(plan, carrera) for plan, carrera, _ in planes_sin_escuela],
        )
    )
    agregar("")

    seccion(lineas, "3) Detalle de los planes")
    agregar(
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
            [
                (
                    plan,
                    None,
                    "VIGENTE" if estado == "V" else "HISTORICO",
                    None,
                    "",
                    "",
                    "",
                    f"estado_oficial={estado}",
                )
                for plan, _, estado in planes_sin_escuela
            ],
        )
    )
    agregar("")

    seccion(lineas, "4) Materias usadas por estas carreras")
    agregar("-- Se actualizan si ya fueron cargadas por el script principal.")
    agregar(
        bloque_insert(
            "MATERIA",
            ["codigo_materia", "nombre_materia"],
            [(codigo, materias[codigo]) for codigo in materias_usadas],
            on_duplicate=(
                "nombre_materia = VALUES(nombre_materia)"
            ),
        )
    )
    agregar("")

    seccion(lineas, "5) Relaciones plan-materia")
    agregar(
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
            [
                (plan, materia, None, cuatrimestre, None, 0, None)
                for plan, materia, cuatrimestre in relaciones_sin_escuela
            ],
        )
    )
    agregar("")

    seccion(lineas, "6) Plan vigente por carrera")
    for carrera, plan in sorted(vi_gentes.items()):
        agregar(
            f"UPDATE `CARRERA` SET `plan_vigente` = {sql(plan)} "
            f"WHERE `codigo_carrera` = {sql(carrera)};"
        )
    agregar("")

    seccion(lineas, "7) Verificación final")
    agregar(
        "SELECT 'carreras_sin_escuela' AS control, COUNT(*) AS filas\n"
        "FROM `CARRERA`\n"
        "WHERE codigo_carrera IN ("
        + ", ".join(sql(codigo) for codigo, _ in carreras)
        + ")\n"
        "UNION ALL\n"
        "SELECT 'carreras_pendientes_de_escuela', COUNT(*)\n"
        "FROM `CARRERA`\n"
        "WHERE codigo_carrera IN ("
        + ", ".join(sql(codigo) for codigo, _ in carreras)
        + ") AND id_escuela IS NULL\n"
        "UNION ALL\n"
        "SELECT 'relaciones_sin_plan', COUNT(*)\n"
        "FROM `PLAN_ESTUDIOS_MATERIA` pm\n"
        "LEFT JOIN `PLAN_ESTUDIOS` p ON p.codigo_plan = pm.codigo_plan\n"
        "WHERE p.codigo_plan IS NULL\n"
        "UNION ALL\n"
        "SELECT 'relaciones_sin_materia', COUNT(*)\n"
        "FROM `PLAN_ESTUDIOS_MATERIA` pm\n"
        "LEFT JOIN `MATERIA` m ON m.codigo_materia = pm.codigo_materia\n"
        "WHERE m.codigo_materia IS NULL;"
    )
    agregar("")
    agregar("COMMIT;")
    agregar("")

    OUT_SIN_ESCUELA.write_text(
        "\n".join(lineas), encoding="utf-8", newline="\n"
    )


def main() -> None:
    escuelas, carreras_gestion = leer_gestion_academica()

    carreras_oficiales = {
        texto(fila[0]): texto(fila[1])
        for fila in leer_filas(DATOS_BASE / "carreras.xlsx")
    }
    if len(carreras_oficiales) != 63:
        raise SystemExit(
            f"Se esperaban 63 carreras en datosBase y se encontraron "
            f"{len(carreras_oficiales)}."
        )

    materias = leer_materias()
    planes_oficiales = leer_planes()
    relaciones_oficiales = leer_relaciones(
        materias, planes_oficiales, carreras_oficiales
    )

    carreras_gestion_por_codigo = {
        codigo: (nombre, id_escuela)
        for codigo, nombre, id_escuela in carreras_gestion
    }
    especiales = set(NOMBRES_ESPECIALES)
    faltan_en_datosbase = (
        set(carreras_gestion_por_codigo) - especiales
    ) - set(carreras_oficiales)
    if faltan_en_datosbase:
        raise SystemExit(
            "Carreras de gestion_academica.sql ausentes en datosBase: "
            f"{sorted(faltan_en_datosbase)}."
        )
    if especiales - set(carreras_gestion_por_codigo):
        raise SystemExit(
            "Faltan 069-TI, 093-TI o TUGAU en gestion_academica.sql."
        )
    if especiales & set(carreras_oficiales):
        raise SystemExit(
            "069-TI, 093-TI o TUGAU no deberían estar en datosBase/carreras.xlsx."
        )

    carreras_principales = [
        (
            codigo,
            NOMBRES_ESPECIALES.get(codigo) or carreras_oficiales[codigo],
            id_escuela,
        )
        for codigo, (_, id_escuela) in sorted(carreras_gestion_por_codigo.items())
    ]
    carreras_sin_escuela = [
        (codigo, nombre)
        for codigo, nombre in sorted(carreras_oficiales.items())
        if codigo not in carreras_gestion_por_codigo
    ]

    if len(carreras_principales) != CARRERAS_PRINCIPALES_ESPERADAS:
        raise SystemExit("El listado de carreras principales no tiene 30 filas.")
    if len(carreras_sin_escuela) != CARRERAS_SIN_ESCUELA_ESPERADAS:
        raise SystemExit(
            f"Se esperaban {CARRERAS_SIN_ESCUELA_ESPERADAS} carreras sin "
            f"escuela y se encontraron {len(carreras_sin_escuela)}."
        )

    planes_especiales, relaciones_especiales = leer_planes_especiales(
        materias, planes_oficiales
    )

    demasiado_largas = sorted(
        (len(nombre), codigo, nombre)
        for codigo, nombre in materias.items()
        if len(nombre) > LONGITUD_MAXIMA_NOMBRE_MATERIA
    )
    if demasiado_largas:
        raise SystemExit(
            "Hay materias que superan "
            f"{LONGITUD_MAXIMA_NOMBRE_MATERIA} caracteres y el ALTER de los "
            f"SQL no alcanzaría: {demasiado_largas}"
        )

    vi_gentes_principales = vigentes_por_carrera(
        planes_oficiales, set(carreras_gestion_por_codigo)
    )
    for plan, carrera, _, _, _ in planes_especiales:
        vi_gentes_principales[carrera] = plan

    vi_gentes_sin_escuela = vigentes_por_carrera(
        planes_oficiales, {codigo for codigo, _ in carreras_sin_escuela}
    )

    generar_principal(
        escuelas=escuelas,
        carreras=carreras_principales,
        materias=materias,
        planes_oficiales=planes_oficiales,
        relaciones_oficiales=relaciones_oficiales,
        planes_especiales=planes_especiales,
        relaciones_especiales=relaciones_especiales,
        vi_gentes=vi_gentes_principales,
    )
    generar_sin_escuela(
        carreras=carreras_sin_escuela,
        materias=materias,
        planes_oficiales=planes_oficiales,
        relaciones_oficiales=relaciones_oficiales,
        vi_gentes=vi_gentes_sin_escuela,
    )

    print(f"SQL principal: {OUT_PRINCIPAL}")
    print(f"SQL sin escuela: {OUT_SIN_ESCUELA}")
    print(f"escuelas: {len(escuelas)}")
    print(f"carreras principales: {len(carreras_principales)}")
    print(f"carreras sin escuela: {len(carreras_sin_escuela)}")
    print(f"materias: {len(materias)}")
    print(f"planes especiales: {len(planes_especiales)}")
    print(f"relaciones especiales: {len(relaciones_especiales)}")
    print(
        "relaciones oficiales deduplicadas: "
        f"{len(relaciones_oficiales)}"
    )


if __name__ == "__main__":
    main()

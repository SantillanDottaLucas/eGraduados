"""
Construye el Excel de carga de graduados por carrera a partir de las
planillas históricas de ``A-Documentacion/C-Construccion/graduados x carrera``.

Uso:
    python scripts/construir_datos_graduados_carrera.py

Salidas:
    graduados x carrera/eGradaudos_Construccion_DatosGraduadosCarrera.xlsx
    graduados x carrera/eGradaudos_Construccion_DatosGraduadosCarrera_Observaciones.xlsx

No modifica la base de datos. La carga se realiza con
``academico.servicios.moduloCarga.carga_datos.CargaDatos.cargar_excel``.

Reglas acordadas:
  * Enfermería: 046→046, 047→047 y 093 se divide por título entre 093
    (Licenciado/a) y 093-TI (Enfermero/Intermedio).
  * Duplicados (DNI + carrera): se conserva el egreso más antiguo. Si hay
    empate de fecha, se conserva el nombre corroborado por los archivos
    por año; si no, el apellido más completo.
  * Se corrigen solo 11 DNI seguros. Los 8 dudosos se dejan como están.
  * Se completa lo faltante con ``graduados x año`` (promedio con aplazo,
    SOSA y PALACIO).
  * Se excluyen VAZQUEZ (sin ingreso) y la carpeta ``otros/``.
"""

from __future__ import annotations

import os
import re
import sys
import unicodedata
from datetime import date, datetime
from difflib import SequenceMatcher
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parent
PROJECT = BASE.parent
CONSTRUCCION = PROJECT.parent / "A-Documentacion" / "C-Construccion"

CARRERAS_DIR = next(
    ruta
    for ruta in CONSTRUCCION.iterdir()
    if ruta.is_dir() and ruta.name.startswith("graduados x c")
)
ANIOS_DIR = next(
    ruta
    for ruta in CONSTRUCCION.iterdir()
    if ruta.is_dir() and ruta.name.startswith("graduados x a")
)

TARGET = CARRERAS_DIR / "eGradaudos_Construccion_DatosGraduadosCarrera.xlsx"
OBSERVACIONES = (
    CARRERAS_DIR
    / "eGradaudos_Construccion_DatosGraduadosCarrera_Observaciones.xlsx"
)

COLUMNAS = [
    "dni",
    "nombre",
    "apellido",
    "promedio_sin_aplazo",
    "promedio_con_aplazo",
    "fecha_ingreso_carrera",
    "fecha_egreso_carrera",
    "codigo_carrera",
    "nombre_carrera",
]

SIN_INGRESO = {
    "20237624",  # VAZQUEZ, Miriam Liliana (004, egreso 1992-11-11)
}

# Correcciones de alta confianza: el DNI original no existe en los archivos
# por año y el DNI nuevo pertenece a una única persona. Las que no están acá
# se dejan como vienen en la planilla y quedan documentadas.
CORRECCIONES_DNI = {
    "2800906": "28009061",    # CULUN, Betiana Carola
    "21679842": "21670842",   # MOHAMED, Diego Rodrigo
    "32744188": "3274418",    # OJEDA, Carlos Ruben
    "18827778": "18837778",   # JARA SALDIVIA, Alejandra Viviana
    "32551825": "35551825",   # TRONCOSO, Alejandro Sebastián
    "36107500": "36106500",   # VIDAL, Carolina Elizabet
    "34295050": "34295020",   # ZANEK, Victoria Eliana
    "95036602": "95063602",   # AGUILANTE SOTO, Carmen Gloria
    "33096773": "36096733",   # LOPEZ, Valentina Elizabeth
    "40628448": "40628488",   # GONZALEZ, Carolina Macarena
}

# Caso especial: además del DNI, la fecha de egreso estaba corrida un año.
TORREZ_DNI_ORIGINAL = "26566883"
TORREZ_DNI_CORREGIDO = "26556883"

# DNIs que se dejan como vienen en la planilla porque la coincidencia con
# los archivos por año es dudosa o no concluyente. Quedan documentados.
DNIS_DUDOSOS = {
    "23626041": "Coincidencia dudosa o no concluyente en los archivos por año.",
    "22087914": "Coincidencia dudosa o no concluyente en los archivos por año.",
    "31738384": "Coincidencia dudosa o no concluyente en los archivos por año.",
    "36105566": "Coincidencia dudosa o no concluyente en los archivos por año.",
    "35570445": "Coincidencia dudosa o no concluyente en los archivos por año.",
    "34525442": "Coincidencia dudosa o no concluyente en los archivos por año.",
    "33285539": "Coincidencia dudosa o no concluyente en los archivos por año.",
    "37048889": "Coincidencia dudosa o no concluyente en los archivos por año.",
}

OTROS_DIR = CARRERAS_DIR / "otros"


# ==================================================
# Utilidades
# ==================================================

def normalizar(texto: object) -> str:
    """Clave de comparación: sin acentos, minúsculas y espacios colapsados."""
    if texto is None:
        return ""
    valor = unicodedata.normalize("NFKD", str(texto))
    valor = "".join(c for c in valor if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", valor).strip().casefold()


def sin_datos(valor: object) -> bool:
    if valor is None:
        return True
    try:
        return bool(pd.isna(valor))
    except (TypeError, ValueError):
        return False


def columna(datos: pd.DataFrame, *candidatos: str) -> str | None:
    """Devuelve la primera columna cuyo nombre contenga algún candidato."""
    candidatos_norm = [normalizar(c) for c in candidatos]
    for nombre in datos.columns:
        nombre_norm = normalizar(nombre)
        for candidato in candidatos_norm:
            if candidato in nombre_norm:
                return nombre
    return None


def leer_hojas(ruta: Path) -> list[tuple[str, pd.DataFrame]]:
    """Lee todas las hojas de un Excel y devuelve solo las que tienen tabla."""
    libro = pd.ExcelFile(ruta)
    resultado: list[tuple[str, pd.DataFrame]] = []

    for hoja in libro.sheet_names:
        datos = libro.parse(hoja, header=None, dtype=object)
        if datos.empty:
            continue

        fila_encabezado = None
        for indice in range(min(6, len(datos))):
            valores = [
                normalizar(valor)
                for valor in datos.iloc[indice].tolist()
                if not sin_datos(valor)
            ]
            if "dni" in valores and any(
                "apellido" in valor or "graduado" in valor
                for valor in valores
            ):
                fila_encabezado = indice
                break

        if fila_encabezado is None:
            continue

        encabezados = [
            str(valor).strip() if not sin_datos(valor) else f"col{i}"
            for i, valor in enumerate(
                datos.iloc[fila_encabezado].tolist()
            )
        ]
        tabla = datos.iloc[fila_encabezado + 1 :].copy()

        vistos: dict[str, int] = {}
        columnas: list[str] = []
        for encabezado in encabezados:
            nombre = encabezado
            if nombre in vistos:
                vistos[nombre] += 1
                nombre = f"{nombre}_{vistos[nombre]}"
            else:
                vistos[nombre] = 1
            columnas.append(nombre)
        tabla.columns = columnas
        tabla = tabla.dropna(how="all")
        if not tabla.empty:
            resultado.append((hoja, tabla))

    return resultado


def limpiar_dni(valor: object) -> str:
    if sin_datos(valor):
        return ""
    if isinstance(valor, float) and valor.is_integer():
        texto = str(int(valor))
    elif isinstance(valor, int):
        texto = str(valor)
    else:
        texto = str(valor).strip()
    return re.sub(r"\D", "", texto)


def parsear_promedio(valor: object) -> float | None:
    if sin_datos(valor):
        return None
    if isinstance(valor, (datetime, date, pd.Timestamp)):
        return None
    texto = str(valor).strip().replace(" ", "").replace(",", ".")
    if not texto:
        return None
    try:
        numero = float(texto)
    except (TypeError, ValueError):
        return None
    if not 0 <= numero <= 10:
        return None
    return round(numero, 2)


def parsear_anio(valor: object) -> int | None:
    if sin_datos(valor):
        return None
    if isinstance(valor, (datetime, date, pd.Timestamp)):
        return valor.year
    coincidencia = re.search(r"(19|20)\d{2}", str(valor))
    return int(coincidencia.group(0)) if coincidencia else None


def parsear_fecha(valor: object) -> pd.Timestamp | None:
    if sin_datos(valor):
        return None
    fecha = pd.to_datetime(valor, dayfirst=True, errors="coerce")
    return None if pd.isna(fecha) else fecha


def separar_nombre(valor: object) -> tuple[str, str]:
    """Separa ``APELLIDO, NOMBRE`` y tolera los casos sin coma."""
    texto = re.sub(r"\s+", " ", str(valor)).strip()
    if "," in texto:
        apellido, nombre = texto.split(",", 1)
        return apellido.strip().strip("."), nombre.strip()

    tokens = texto.split(" ")
    corte = 0
    for indice, token in enumerate(tokens):
        if token.endswith("."):
            corte = indice
            break
    apellido = " ".join(tokens[: corte + 1]).strip().strip(".")
    nombre = " ".join(tokens[corte + 1 :]).strip()
    return apellido, nombre


# ==================================================
# Lectura de los archivos por año
# ==================================================

def leer_anios() -> pd.DataFrame:
    filas: list[pd.DataFrame] = []

    for ruta in sorted(ANIOS_DIR.iterdir()):
        if ruta.suffix.lower() not in (".xlsx", ".xls"):
            continue
        for hoja, tabla in leer_hojas(ruta):
            col_dni = columna(tabla, "dni")
            col_nombre = columna(tabla, "apellido y nombre", "graduado")
            if not col_dni or not col_nombre:
                continue

            col_titulo = columna(tabla, "título", "titulo")
            col_egreso = columna(tabla, "fecha egreso", "egreso")
            col_ingreso = columna(tabla, "fecha ingreso", "ingreso")
            col_sa = columna(tabla, "s/apla", "sin apla")
            col_ca = columna(tabla, "c/apla", "con apla")
            col_codigo = columna(tabla, "código", "codigo")

            filas.append(
                pd.DataFrame(
                    {
                        "_dni": tabla[col_dni].map(limpiar_dni),
                        "_nombre": tabla[col_nombre].map(
                            lambda valor: (
                                str(valor).strip()
                                if not sin_datos(valor)
                                else ""
                            )
                        ),
                        "_titulo": (
                            tabla[col_titulo] if col_titulo else None
                        ),
                        "_codigo": (
                            tabla[col_codigo] if col_codigo else None
                        ),
                        "_egreso": (
                            tabla[col_egreso].map(parsear_fecha)
                            if col_egreso
                            else None
                        ),
                        "_ingreso": (
                            tabla[col_ingreso] if col_ingreso else None
                        ),
                        "_sa": tabla[col_sa] if col_sa else None,
                        "_ca": tabla[col_ca] if col_ca else None,
                        "_archivo": ruta.name,
                        "_hoja": hoja,
                    }
                )
            )

    if not filas:
        raise RuntimeError("No se encontraron archivos por año utilizables.")

    anios = pd.concat(filas, ignore_index=True)
    anios["_egreso"] = pd.to_datetime(
        anios["_egreso"], errors="coerce"
    )
    anios["_fecha"] = anios["_egreso"].dt.date
    return anios


def buscar_en_anios(
    anios: pd.DataFrame,
    nombre: str,
    egreso: pd.Timestamp | None,
    dni: str,
    *,
    estricto: bool = False,
) -> pd.Series | None:
    """
    Busca la fila de ``graduados x año`` que corresponde a una fila.

    Primero intenta por DNI y fecha exacta; luego por nombre y fecha
    (tolerando tipeos menores). Si ``estricto`` es falso, cae a buscar
    por DNI o por nombre en cualquier fecha (sirve para completar datos
    faltantes o clasificar Enfermería).
    """
    if egreso is not None and not sin_datos(egreso):
        mismo_dia = anios[anios["_fecha"] == egreso.date()]
        if not mismo_dia.empty:
            if dni:
                exacto = mismo_dia[mismo_dia["_dni"] == dni]
                if not exacto.empty:
                    return exacto.iloc[0]

            nombre_norm = normalizar(nombre)
            similitudes = mismo_dia["_nombre"].map(
                lambda valor: SequenceMatcher(
                    None, normalizar(valor), nombre_norm
                ).ratio()
            )
            indice = similitudes.idxmax()
            if similitudes.loc[indice] >= 0.90:
                return mismo_dia.loc[indice]

    if estricto:
        return None

    if dni:
        por_dni = anios[anios["_dni"] == dni]
        if not por_dni.empty:
            nombre_norm = normalizar(nombre)
            mismo_nombre = por_dni[
                por_dni["_nombre"].map(normalizar) == nombre_norm
            ]
            if not mismo_nombre.empty:
                return mismo_nombre.sort_values("_egreso").iloc[-1]
            return por_dni.sort_values("_egreso").iloc[-1]

    nombre_norm = normalizar(nombre)
    mismo_nombre = anios[
        anios["_nombre"].map(normalizar) == nombre_norm
    ]
    if not mismo_nombre.empty:
        return mismo_nombre.sort_values("_egreso").iloc[-1]

    return None


# ==================================================
# Lectura de los archivos por carrera
# ==================================================

def leer_carreras() -> tuple[pd.DataFrame, list[dict]]:
    filas: list[dict] = []
    incidencias: list[dict] = []

    for ruta in sorted(CARRERAS_DIR.iterdir()):
        if ruta.suffix.lower() not in (".xlsx", ".xls"):
            continue
        if ruta.name == TARGET.name:
            continue

        coincidencia = re.match(
            r"^(\d+(?:-TI)?)\s*[-_]\s*(.*)$", ruta.stem
        )
        codigo = coincidencia.group(1) if coincidencia else ""

        for hoja, tabla in leer_hojas(ruta):
            col_nombre = columna(
                tabla, "nombre y apellido", "apellido y nombre", "graduado"
            )
            col_dni = columna(tabla, "dni")
            col_ingreso = columna(tabla, "ingreso")
            col_egreso = columna(tabla, "egreso")
            col_promedio = columna(tabla, "promedio")

            if not all(
                [col_nombre, col_dni, col_ingreso, col_egreso, col_promedio]
            ):
                incidencias.append(
                    {
                        "archivo": ruta.name,
                        "hoja": hoja,
                        "motivo": "No se reconocieron todas las columnas",
                    }
                )
                continue

            for _, fila in tabla.iterrows():
                if sin_datos(fila[col_dni]) and sin_datos(fila[col_nombre]):
                    continue
                filas.append(
                    {
                        "orden": len(filas),
                        "codigo": codigo,
                        "archivo": ruta.name,
                        "hoja": hoja,
                        "nombre_raw": (
                            str(fila[col_nombre]).strip()
                            if not sin_datos(fila[col_nombre])
                            else ""
                        ),
                        "dni": limpiar_dni(fila[col_dni]),
                        "ingreso_raw": fila[col_ingreso],
                        "egreso": parsear_fecha(fila[col_egreso]),
                        "promedio_raw": fila[col_promedio],
                    }
                )

    return pd.DataFrame(filas), incidencias


# ==================================================
# Documentación de decisiones
# ==================================================

def construir_dnis_dudosos(carreras: pd.DataFrame) -> pd.DataFrame:
    """Documenta los DNI que se conservan sin corregir."""
    filas: list[dict] = []

    for dni, motivo in DNIS_DUDOSOS.items():
        coincidencias = carreras[carreras["dni"] == dni]
        if coincidencias.empty:
            continue
        filas.append(
            {
                "dni": dni,
                "nombre": coincidencias.iloc[0]["nombre_raw"],
                "codigo_carrera": ", ".join(
                    sorted(set(coincidencias["codigo"].astype(str)))
                ),
                "archivo": "; ".join(
                    sorted(set(coincidencias["archivo"].astype(str)))
                ),
                "hoja": "; ".join(
                    sorted(set(coincidencias["hoja"].astype(str)))
                ),
                "motivo": motivo,
            }
        )

    return pd.DataFrame(filas)


def construir_exclusiones(descartados: list[dict]) -> pd.DataFrame:
    """Documenta la carpeta ``otros/`` y las filas descartadas."""
    filas: list[dict] = []

    if OTROS_DIR.is_dir():
        for ruta in sorted(OTROS_DIR.iterdir()):
            if ruta.suffix.lower() not in (".xlsx", ".xls"):
                continue
            coincidencia = re.match(r"^(\d{3})", ruta.stem)
            if coincidencia:
                motivo = (
                    "Carpeta otros/: el código "
                    f"{coincidencia.group(1)} no existe en la tabla Carrera."
                )
            else:
                motivo = (
                    "Carpeta otros/: título docente sin código de carrera."
                )
            filas.append(
                {
                    "archivo": f"otros/{ruta.name}",
                    "tipo": "Archivo",
                    "motivo": motivo,
                }
            )

    for fila in descartados:
        if fila["dni"] in SIN_INGRESO:
            filas.append(
                {
                    "archivo": fila["archivo"],
                    "tipo": "Graduado",
                    "motivo": (
                        f"DNI {fila['dni']} ({fila['nombre']}): "
                        f"{fila['motivo']}"
                    ),
                }
            )

    return pd.DataFrame(filas)


def construir_criterios() -> pd.DataFrame:
    """Resume las reglas aplicadas al armado del archivo."""
    filas = [
        (
            "Fuente primaria",
            "21 archivos de «graduados x carrera» (257 hojas, "
            "1051 filas de datos).",
        ),
        (
            "Fuente secundaria",
            "Archivos de «graduados x año» para títulos, DNI, "
            "promedios y promedio con aplazo.",
        ),
        (
            "Enfermería",
            "046→046, 047→047. El código 093 se divide por título: "
            "093 (Licenciado/a) y 093-TI (Enfermero/Intermedio).",
        ),
        (
            "Duplicados (DNI + carrera)",
            "Se conserva el egreso más antiguo. Si hay empate de fecha, "
            "se conserva el nombre corroborado por los archivos por año.",
        ),
        (
            "DNI",
            "Se aplican 11 correcciones seguras. Los 8 DNI dudosos se "
            "dejan como vienen en la planilla y se documentan aparte.",
        ),
        (
            "Promedios",
            "Se normalizan espacios y comas. El promedio con aplazo se "
            "completa solo con coincidencia exacta por fecha.",
        ),
        (
            "Exclusiones",
            "VAZQUEZ (sin año de ingreso y sin fuente para completarlo) "
            "y la carpeta «otros/» (códigos 002/019 inexistentes en "
            "Carrera y títulos docentes sin código).",
        ),
        (
            "Carga",
            "Se cargan las 1042 filas con CargaDatos.cargar_excel. Las "
            "relaciones existentes que no están en el archivo no se "
            "eliminan.",
        ),
        (
            "RelacionesBD",
            "La hoja RelacionesBD es una foto de la base antes de la "
            "carga. Las relaciones marcadas «No» no se eliminan y se "
            "conservan en la base.",
        ),
    ]
    return pd.DataFrame(filas, columns=["criterio", "detalle"])


# ==================================================
# Construcción
# ==================================================

def construir() -> tuple[pd.DataFrame, dict]:
    anios = leer_anios()
    carreras, incidencias_lectura = leer_carreras()

    if carreras.empty:
        raise RuntimeError("No se extrajo ninguna fila de graduados.")

    total_fuente = len(carreras)
    descartados: list[dict] = []
    correcciones: list[dict] = []
    enriquecimientos: list[dict] = []
    clasificacion_093: list[dict] = []

    # ---- Correcciones de DNI ----
    dnis_en_anios = set(anios["_dni"])

    for indice, fila in carreras.iterrows():
        dni = fila["dni"]
        if dni in CORRECCIONES_DNI and dni not in dnis_en_anios:
            nuevo = CORRECCIONES_DNI[dni]
            candidatos = anios[anios["_dni"] == nuevo]
            if (
                not candidatos.empty
                and candidatos["_nombre"].map(normalizar).nunique() == 1
            ):
                carreras.at[indice, "dni"] = nuevo
                correcciones.append(
                    {
                        "dni_original": dni,
                        "dni_corregido": nuevo,
                        "nombre": fila["nombre_raw"],
                        "archivo": fila["archivo"],
                        "hoja": fila["hoja"],
                    }
                )

    for indice, fila in carreras.iterrows():
        if fila["dni"] != TORREZ_DNI_ORIGINAL:
            continue
        candidatos = anios[
            (anios["_dni"] == TORREZ_DNI_CORREGIDO)
            & (
                anios["_nombre"].map(normalizar)
                == normalizar(fila["nombre_raw"])
            )
        ]
        if not candidatos.empty:
            carreras.at[indice, "dni"] = TORREZ_DNI_CORREGIDO
            carreras.at[indice, "egreso"] = candidatos.iloc[0]["_egreso"]
            correcciones.append(
                {
                    "dni_original": TORREZ_DNI_ORIGINAL,
                    "dni_corregido": TORREZ_DNI_CORREGIDO,
                    "nombre": fila["nombre_raw"],
                    "archivo": fila["archivo"],
                    "hoja": fila["hoja"],
                }
            )

    # ---- Limpieza de nombre, promedio e ingreso ----
    carreras["apellido"] = carreras["nombre_raw"].map(
        lambda valor: separar_nombre(valor)[0]
    )
    carreras["nombre"] = carreras["nombre_raw"].map(
        lambda valor: separar_nombre(valor)[1]
    )
    carreras["promedio"] = carreras["promedio_raw"].map(parsear_promedio)
    carreras["promedio_con"] = None
    carreras["ingreso"] = carreras["ingreso_raw"].map(parsear_anio)

    # ---- Enriquecimiento de datos faltantes ----
    for indice, fila in carreras.iterrows():
        necesita = (
            sin_datos(fila["egreso"])
            or sin_datos(fila["ingreso"])
            or sin_datos(fila["promedio"])
        )
        if not necesita:
            continue

        coincidencia = buscar_en_anios(
            anios,
            fila["nombre_raw"],
            fila["egreso"],
            fila["dni"],
        )
        if coincidencia is None:
            continue

        cambios: list[str] = []

        if sin_datos(carreras.at[indice, "egreso"]) and not sin_datos(
            coincidencia["_egreso"]
        ):
            carreras.at[indice, "egreso"] = coincidencia["_egreso"]
            cambios.append("egreso")

        if sin_datos(carreras.at[indice, "ingreso"]):
            ingreso = parsear_anio(coincidencia["_ingreso"])
            if ingreso is not None:
                carreras.at[indice, "ingreso"] = ingreso
                cambios.append("ingreso")

        if sin_datos(carreras.at[indice, "promedio"]):
            promedio = parsear_promedio(coincidencia["_sa"])
            if promedio is not None:
                carreras.at[indice, "promedio"] = promedio
                cambios.append("promedio_sin_aplazo")

        if cambios:
            enriquecimientos.append(
                {
                    "dni": fila["dni"],
                    "nombre": fila["nombre_raw"],
                    "campos": ", ".join(cambios),
                    "archivo_origen": coincidencia["_archivo"],
                    "hoja_origen": coincidencia["_hoja"],
                    "archivo_destino": fila["archivo"],
                    "hoja_destino": fila["hoja"],
                }
            )

    # ---- Promedio con aplazo (solo coincidencia exacta por fecha) ----
    for indice, fila in carreras.iterrows():
        coincidencia = buscar_en_anios(
            anios,
            fila["nombre_raw"],
            fila["egreso"],
            fila["dni"],
            estricto=True,
        )
        if coincidencia is None:
            continue
        promedio = parsear_promedio(coincidencia["_ca"])
        if promedio is not None:
            carreras.at[indice, "promedio_con"] = promedio

    # ---- Enfermería: dividir 093 por título ----
    for indice, fila in carreras.iterrows():
        if fila["codigo"] != "093":
            continue

        coincidencia = buscar_en_anios(
            anios,
            fila["nombre_raw"],
            fila["egreso"],
            fila["dni"],
        )
        titulo = ""
        if coincidencia is not None and not sin_datos(
            coincidencia["_titulo"]
        ):
            titulo = str(coincidencia["_titulo"]).strip()

        titulo_norm = normalizar(titulo)
        if "licenciad" in titulo_norm:
            nuevo_codigo = "093"
        elif "enfermer" in titulo_norm or "intermedio" in titulo_norm:
            nuevo_codigo = "093-TI"
        else:
            # Último recurso: cualquier fila del mismo DNI.
            por_dni = anios[anios["_dni"] == fila["dni"]]
            titulos = {
                normalizar(valor)
                for valor in por_dni["_titulo"].dropna()
            }
            if any("licenciad" in valor for valor in titulos):
                nuevo_codigo = "093"
            else:
                nuevo_codigo = "093-TI"
            clasificacion_093.append(
                {
                    "dni": fila["dni"],
                    "nombre": fila["nombre_raw"],
                    "archivo": fila["archivo"],
                    "hoja": fila["hoja"],
                    "titulo_detectado": titulo,
                    "codigo_asignado": nuevo_codigo,
                    "motivo": "Sin coincidencia exacta por título",
                }
            )

        carreras.at[indice, "codigo"] = nuevo_codigo

    # ---- Duplicados (DNI + carrera): conservar el egreso más antiguo ----
    carreras["clave"] = carreras["dni"] + "|" + carreras["codigo"]

    def nombre_corroborado(fila: pd.Series) -> bool:
        texto = normalizar(f"{fila['apellido']}, {fila['nombre']}")
        candidatos = anios[anios["_dni"] == fila["dni"]]
        return any(
            normalizar(valor) == texto
            for valor in candidatos["_nombre"]
        )

    duplicados: list[dict] = []
    a_descartar: set[int] = set()

    for _, grupo in carreras.groupby("clave", sort=False):
        if len(grupo) < 2:
            continue

        fecha_minima = grupo["egreso"].min()
        candidatos = grupo[grupo["egreso"] == fecha_minima]

        if len(candidatos) == 1:
            conservado = candidatos.index[0]
        else:
            corroborados = [
                indice
                for indice in candidatos.index
                if nombre_corroborado(candidatos.loc[indice])
            ]
            if len(corroborados) == 1:
                conservado = corroborados[0]
            else:
                conservado = max(
                    candidatos.index,
                    key=lambda indice: (
                        len(
                            str(
                                candidatos.at[indice, "apellido"]
                            ).split()
                        ),
                        -candidatos.at[indice, "orden"],
                    ),
                )

        for indice, fila in grupo.iterrows():
            estado = "conservado" if indice == conservado else "descartado"
            if estado == "descartado":
                a_descartar.add(indice)
            duplicados.append(
                {
                    "dni": fila["dni"],
                    "codigo_carrera": fila["codigo"],
                    "estado": estado,
                    "nombre": fila["nombre_raw"],
                    "ingreso": fila["ingreso"],
                    "egreso": fila["egreso"],
                    "promedio_sin_aplazo": fila["promedio"],
                    "archivo": fila["archivo"],
                    "hoja": fila["hoja"],
                }
            )

    # ---- Descartar duplicados y filas sin datos obligatorios ----
    final = carreras.drop(index=list(a_descartar)).copy()

    for indice, fila in final.iterrows():
        motivos: list[str] = []

        if fila["dni"] in SIN_INGRESO:
            motivos.append(
                "Sin año de ingreso a la carrera y sin fuente para completarlo"
            )
        elif not fila["dni"]:
            motivos.append("DNI vacío")
        elif not (7 <= len(fila["dni"]) <= 8):
            motivos.append("DNI fuera de 7-8 dígitos")

        if not fila["nombre"] or not fila["apellido"]:
            motivos.append("Nombre o apellido vacío")
        if sin_datos(fila["ingreso"]) and fila["dni"] not in SIN_INGRESO:
            motivos.append("Sin año de ingreso a la carrera")
        if sin_datos(fila["egreso"]):
            motivos.append("Sin fecha de egreso")
        if sin_datos(fila["promedio"]):
            motivos.append("Promedio sin aplazo vacío o inválido")
        if (
            not sin_datos(fila["ingreso"])
            and not sin_datos(fila["egreso"])
            and date(int(fila["ingreso"]), 3, 1) >= fila["egreso"].date()
        ):
            motivos.append(
                "El ingreso (1 de marzo) no es anterior al egreso"
            )

        if motivos:
            a_descartar.add(indice)
            descartados.append(
                {
                    "dni": fila["dni"],
                    "nombre": fila["nombre_raw"],
                    "codigo_carrera": fila["codigo"],
                    "archivo": fila["archivo"],
                    "hoja": fila["hoja"],
                    "motivo": "; ".join(motivos),
                }
            )

    final = carreras.drop(index=list(a_descartar)).copy()

    # ---- Nombre canónico por DNI (la variante más reciente) ----
    nombre_por_dni: dict[str, tuple[str, str]] = {}
    for _, fila in final.sort_values("egreso").iterrows():
        nombre_por_dni[fila["dni"]] = (
            fila["nombre"],
            fila["apellido"],
        )

    final["nombre"] = final["dni"].map(
        lambda dni: nombre_por_dni[dni][0]
    )
    final["apellido"] = final["dni"].map(
        lambda dni: nombre_por_dni[dni][1]
    )

    # ---- Nombre de carrera desde la base ----
    sys.path.insert(0, str(PROJECT))
    os.environ.setdefault(
        "DJANGO_SETTINGS_MODULE", "egraduados_core.settings"
    )
    import django

    django.setup()
    from academico.models import Carrera, GraduadoCarrera

    nombres_carrera = dict(
        Carrera.objects.values_list("codigo_carrera", "nombre_carrera")
    )

    codigos = sorted(final["codigo"].unique())
    faltantes_carrera = [
        codigo for codigo in codigos if codigo not in nombres_carrera
    ]
    if faltantes_carrera:
        raise RuntimeError(
            "Hay códigos de carrera que no existen en la base: "
            + ", ".join(faltantes_carrera)
        )

    final["nombre_carrera"] = final["codigo"].map(nombres_carrera)

    # ---- Relaciones actuales de la base (para el informe) ----
    relaciones_bd = pd.DataFrame(
        list(
            GraduadoCarrera.objects.values(
                "dni_graduado_id",
                "codigo_carrera",
                "fecha_egreso_carrera",
                "promedio_sin_aplazo",
            )
        )
    )
    if not relaciones_bd.empty:
        relaciones_bd["clave"] = (
            relaciones_bd["dni_graduado_id"].astype(str)
            + "|"
            + relaciones_bd["codigo_carrera"].astype(str)
        )
        claves_bd = set(relaciones_bd["clave"])
    else:
        claves_bd = set()

    claves_target = set(final["clave"])
    relaciones_nuevas = claves_target - claves_bd
    relaciones_existentes = claves_target & claves_bd
    relaciones_bd_sin_target = claves_bd - claves_target

    dnis_dudosos = construir_dnis_dudosos(carreras)
    exclusiones = construir_exclusiones(descartados)
    criterios = construir_criterios()

    resumen = {
        "filas_fuente": total_fuente,
        "filas_finales": len(final),
        "descartados": len(descartados),
        "duplicados_descartados": len(a_descartar)
        - len(descartados),
        "correcciones_dni": len(correcciones),
        "dnis_dudosos_sin_corregir": len(dnis_dudosos),
        "enriquecimientos": len(enriquecimientos),
        "promedio_con_aplazo_completados": int(
            final["promedio_con"].notna().sum()
        ),
        "clasificacion_093_por_defecto": len(clasificacion_093),
        "relaciones_nuevas": len(relaciones_nuevas),
        "relaciones_existentes": len(relaciones_existentes),
        "relaciones_bd_sin_target": len(relaciones_bd_sin_target),
    }

    # ---- Armado de la salida ----
    final = final.rename(
        columns={
            "promedio": "promedio_sin_aplazo",
            "promedio_con": "promedio_con_aplazo",
            "ingreso": "fecha_ingreso_carrera",
            "egreso": "fecha_egreso_carrera",
            "codigo": "codigo_carrera",
        }
    )
    salida = final[COLUMNAS].copy()
    salida["promedio_sin_aplazo"] = salida[
        "promedio_sin_aplazo"
    ].map(lambda valor: round(valor, 2) if valor is not None else None)
    salida["promedio_con_aplazo"] = salida[
        "promedio_con_aplazo"
    ].map(lambda valor: round(valor, 2) if valor is not None else None)
    salida["fecha_egreso_carrera"] = pd.to_datetime(
        salida["fecha_egreso_carrera"]
    ).dt.date
    salida["fecha_ingreso_carrera"] = salida[
        "fecha_ingreso_carrera"
    ].astype(int)
    salida = salida.sort_values(
        ["codigo_carrera", "apellido", "nombre", "fecha_egreso_carrera"]
    ).reset_index(drop=True)

    informe = {
        "resumen": resumen,
        "descartados": descartados,
        "duplicados": duplicados,
        "correcciones": correcciones,
        "enriquecimientos": enriquecimientos,
        "clasificacion_093": clasificacion_093,
        "incidencias_lectura": incidencias_lectura,
        "relaciones_bd": relaciones_bd,
        "relaciones_bd_sin_target": relaciones_bd_sin_target,
        "relaciones_existentes": relaciones_existentes,
        "dnis_dudosos": dnis_dudosos,
        "exclusiones": exclusiones,
        "criterios": criterios,
        "final": final,
    }

    return salida, informe


# ==================================================
# Escritura
# ==================================================

def escribir_salidas(salida: pd.DataFrame, informe: dict) -> None:
    salida.to_excel(TARGET, index=False, sheet_name="Datos")

    resumen = informe["resumen"]
    resumen_df = pd.DataFrame(
        [
            {"indicador": clave, "valor": valor}
            for clave, valor in resumen.items()
        ]
    )

    por_carrera = (
        salida.groupby(["codigo_carrera", "nombre_carrera"])
        .size()
        .reset_index(name="filas")
        .sort_values("codigo_carrera")
    )

    descartados = pd.DataFrame(informe["descartados"])
    duplicados = pd.DataFrame(informe["duplicados"])
    correcciones = pd.DataFrame(informe["correcciones"])
    enriquecimientos = pd.DataFrame(informe["enriquecimientos"])
    clasificacion = pd.DataFrame(informe["clasificacion_093"])
    incidencias = pd.DataFrame(informe["incidencias_lectura"])
    dnis_dudosos = informe["dnis_dudosos"]
    exclusiones = informe["exclusiones"]
    criterios = informe["criterios"]

    relaciones_bd = informe["relaciones_bd"]
    if not relaciones_bd.empty:
        relaciones_bd = relaciones_bd[
            [
                "dni_graduado_id",
                "codigo_carrera",
                "fecha_egreso_carrera",
                "promedio_sin_aplazo",
            ]
        ].rename(
            columns={
                "dni_graduado_id": "dni",
                "fecha_egreso_carrera": "fecha_egreso_bd",
                "promedio_sin_aplazo": "promedio_bd",
            }
        )
        relaciones_bd["en_target"] = relaciones_bd["dni"].astype(
            str
        ) + "|" + relaciones_bd["codigo_carrera"].astype(str)
        relaciones_bd["en_target"] = relaciones_bd["en_target"].isin(
            informe["relaciones_existentes"]
        )
        relaciones_bd["en_target"] = relaciones_bd["en_target"].map(
            {True: "Sí", False: "No"}
        )

    with pd.ExcelWriter(OBSERVACIONES, engine="openpyxl") as writer:
        resumen_df.to_excel(writer, sheet_name="Resumen", index=False)
        por_carrera.to_excel(writer, sheet_name="PorCarrera", index=False)

        hojas = [
            ("Criterios", criterios),
            ("Descartados", descartados),
            ("Duplicados", duplicados),
            ("CorreccionesDNI", correcciones),
            ("DNIsDudosos", dnis_dudosos),
            ("Exclusiones", exclusiones),
            ("Enriquecimientos", enriquecimientos),
            ("Clasificacion093", clasificacion),
            ("IncidenciasLectura", incidencias),
            ("RelacionesBD", relaciones_bd),
        ]
        for nombre, datos in hojas:
            if datos is None or datos.empty:
                continue
            datos.to_excel(writer, sheet_name=nombre, index=False)


def main() -> None:
    salida, informe = construir()
    escribir_salidas(salida, informe)

    resumen = informe["resumen"]
    print("Archivos generados:")
    print(f"  - {TARGET}")
    print(f"  - {OBSERVACIONES}")
    print()
    for clave, valor in resumen.items():
        print(f"  {clave}: {valor}")
    print()
    print("Totales por carrera:")
    por_carrera = (
        salida.groupby(["codigo_carrera", "nombre_carrera"])
        .size()
        .reset_index(name="filas")
        .sort_values("codigo_carrera")
    )
    print(por_carrera.to_string(index=False))


if __name__ == "__main__":
    main()

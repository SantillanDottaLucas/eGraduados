"""
Construcción del contexto completo de un analítico a partir de la
base de datos (opción B: los datos del documento siempre se leen
de la base; no hay snapshots).

También genera el .docx descargable a partir de ese contexto.
"""

import math
import re
from datetime import date
from functools import lru_cache
from pathlib import Path

from django.conf import settings
from django.db.models import Prefetch

from academico.models import (
    Carrera,
    CarreraResolucion,
    DatosNacimiento,
    Graduado,
    GraduadoCarrera,
    GraduadoExamen,
    Resolucion,
    Secundario,
    Titulo,
    TipoResolucion,
)
from academico.servicios.moduloAnalitico.compactacion import (
    asegurar_dos_paginas,
)
from academico.servicios.moduloAnalitico.plan_estudios import (
    verificar_filas,
)
from academico.servicios.moduloAnalitico.utilidades_texto import (
    dni_con_puntos,
    fecha_larga,
    fecha_larga_letras,
    fecha_nacimiento_larga,
    nota_a_letras,
    promedio_a_letras,
    anio_con_punto,
    tipo_examen_legible,
)


def _resolver_graduado(dni):
    """
    Devuelve el Graduado a partir de su DNI.

    Se acepta también una instancia de Graduado para no romper a
    los llamadores que ya tenían el objeto cargado.
    """

    if isinstance(dni, Graduado):
        return dni

    return Graduado.objects.get(pk=dni)


def _resoluciones_de_carrera(carrera):
    """Resoluciones asociadas a la carrera, agrupadas por tipo."""

    orden = [
        TipoResolucion.INSTITUCIONAL,
        TipoResolucion.MINISTERIAL_NACIONAL,
        TipoResolucion.OTRO_INSTRUMENTO,
    ]
    etiquetas = dict(TipoResolucion.choices)

    asociadas = (
        carrera.resoluciones
        .select_related("resolucion")
        .order_by("resolucion")
    )

    grupos = []

    for clave in orden:
        grupos.append({
            "clave": clave,
            "etiqueta": etiquetas[clave],
            "items": [
                fila.resolucion
                for fila in asociadas
                if fila.resolucion.tipo_resolucion == clave
            ],
        })

    return grupos


def resoluciones_seleccionadas(carrera):
    """Ids de resoluciones asociadas a la carrera."""

    return set(
        carrera.resoluciones.values_list("resolucion", flat=True)
    )


def texto_resoluciones(agrupadas):
    """
    Arma las cadenas de resoluciones para el documento:
    institucionales, ministeriales y otros instrumentos.
    """

    institucionales = next(
        (g["items"] for g in agrupadas
         if g["clave"] == TipoResolucion.INSTITUCIONAL),
        [],
    )
    ministeriales = next(
        (g["items"] for g in agrupadas
         if g["clave"] == TipoResolucion.MINISTERIAL_NACIONAL),
        [],
    )
    otros = next(
        (g["items"] for g in agrupadas
         if g["clave"] == TipoResolucion.OTRO_INSTRUMENTO),
        [],
    )

    if institucionales:
        cuerpo = ", ".join(f"N.° {r}" for r in institucionales)
        texto_institucionales = f"Resoluciones {cuerpo}"
    else:
        texto_institucionales = "-"

    if ministeriales:
        texto_ministeriales = " y ".join(str(r) for r in ministeriales)
    else:
        texto_ministeriales = "-"

    if otros:
        texto_otros = " y ".join(str(r) for r in otros)
    else:
        texto_otros = "-"

    return (
        texto_institucionales,
        texto_ministeriales,
        texto_otros,
    )


# La columna «ESPACIO CURRICULAR» mide 2977 dxa (5,25 cm) con
# márgenes de 108 dxa a cada lado. El texto va en Arial 9 pt: cuando
# ocupa 2 o más renglones, la fila completa lleva una línea de guiones.
ANCHO_CELDA_MATERIA_DXA = 2977
MARGEN_CELDA_MATERIA_DXA = 108
PUNTOS_POR_DXA = 1 / 20
TAMANO_FUENTE_MATERIA_PT = 9
LIMITE_LINEA_MATERIA = (
    ANCHO_CELDA_MATERIA_DXA - 2 * MARGEN_CELDA_MATERIA_DXA
) * PUNTOS_POR_DXA
MIN_RENGLONES_CON_GUION = 2
MAX_GUIONES_MATERIA = 36

# Anchos útiles de las 8 columnas de una fila de materia, en dxa.
# Surgen de los tabuladores a la derecha de las plantillas (o del
# ancho de celda menos márgenes en «ESPACIO CURRICULAR»).
ANCHOS_UTILES_COLUMNAS_DXA = {
    "orden": 497,
    "anio": 427,
    "espacio": 2620,
    "nota": 994,
    "fecha": 1136,
    "tipo": 1136,
    "respaldo": 1702,
    "folio": 577,
}

_RUTAS_FUENTE_MATERIA = (
    Path(r"C:\Windows\Fonts\arial.ttf"),
    Path("/usr/share/fonts/truetype/msttcorefonts/Arial.ttf"),
    Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
)

_ANCHOS_ESTRECHOS = set("iljI.,:;'!|()[] ")
_ANCHOS_ANCHOS = set("mwMW@%")


@lru_cache(maxsize=1)
def _fuente_materia():
    """Fuente Arial 9 pt, o ``None`` si Pillow/la fuente no están."""

    try:
        from PIL import ImageFont
    except ImportError:
        return None

    for ruta in _RUTAS_FUENTE_MATERIA:
        if not ruta.is_file():
            continue

        try:
            return ImageFont.truetype(
                str(ruta), TAMANO_FUENTE_MATERIA_PT
            )
        except OSError:
            continue

    return None


def ancho_aproximado(texto):
    """
    Ancho aproximado en «caracteres normales».

    Se conserva como fallback cuando no hay fuente disponible.
    """

    total = 0.0

    for caracter in texto or "":
        if caracter in _ANCHOS_ESTRECHOS:
            total += 0.55
        elif caracter in _ANCHOS_ANCHOS:
            total += 1.4
        else:
            total += 1.0

    return total


def ancho_linea_pt(texto):
    """Ancho real del nombre en la fuente y tamaño de la plantilla."""

    fuente = _fuente_materia()

    if fuente is not None:
        return fuente.getlength(texto or "")

    return ancho_aproximado(texto) / 32 * LIMITE_LINEA_MATERIA


def renglones_materia(nombre):
    """Cantidad de renglones que ocupa el nombre en la celda."""

    return max(
        1, math.ceil(ancho_linea_pt(nombre) / LIMITE_LINEA_MATERIA)
    )


def separador_materia(nombre):
    """
    Guiones para una materia que ocupa 2 o más renglones.

    Devuelve ``""`` cuando el nombre entra en un solo renglón, para
    que la plantilla no agregue ningún párrafo de guiones.
    """

    if renglones_materia(nombre) < MIN_RENGLONES_CON_GUION:
        return ""

    ancho = ancho_linea_pt(nombre)
    guiones = round(
        ancho / LIMITE_LINEA_MATERIA * MAX_GUIONES_MATERIA
    )

    return "-" * min(MAX_GUIONES_MATERIA, max(10, guiones))


def _ancho_guion_pt():
    """Ancho de un guión medido con la misma fuente."""

    fuente = _fuente_materia()

    if fuente is not None:
        return fuente.getlength("-") or 3.0

    return 3.0


def separadores_fila(nombre):
    """
    Guiones de cada columna cuando la fila completa los lleva.

    Devuelve ``{}`` si la materia no alcanza
    ``MIN_RENGLONES_CON_GUION`` renglones.
    """

    if not separador_materia(nombre):
        return {}

    ancho_guion = _ancho_guion_pt()
    separadores = {}

    for clave, ancho_dxa in ANCHOS_UTILES_COLUMNAS_DXA.items():
        cantidad = int(
            (ancho_dxa * PUNTOS_POR_DXA - 2) / ancho_guion
        )
        separadores[clave] = "-" * min(
            MAX_GUIONES_MATERIA, max(3, cantidad)
        )

    return separadores


def examenes_ordenados(dni, carrera):
    """
    Exámenes en el orden y con el año guardados al validar.

    ``dni`` puede ser el DNI del graduado o una instancia de
    Graduado (por compatibilidad con llamadores existentes).

    El usuario puede cambiar las posiciones y el año en la
    previsualización; ``_validar`` persiste ambos en ``GraduadoExamen``.
    Acá se respeta ese dato sin volver a aplicar el plan. El plan se
    consulta únicamente para los avisos de discrepancias.
    """

    examenes = (
        GraduadoExamen.objects
        .filter(
            dni_graduado=dni,
            codigo_carrera=carrera,
        )
        .select_related(
            "id_examen",
            "id_examen__codigo_materia",
        )
    )

    ordenados = sorted(
        examenes,
        key=lambda fila: (
            fila.orden is None,
            fila.orden if fila.orden is not None else 0,
            fila.id_graduado_examen,
        ),
    )

    filas = []

    for indice, examen in enumerate(ordenados, start=1):
        exam = examen.id_examen
        materia = exam.codigo_materia
        acta = exam.acta_respaldatoria
        match_folio = re.search(r"\d{3}$", acta) if acta else None

        if match_folio:
            folio = match_folio.group(0)
        elif acta:
            folio = "—"
        else:
            folio = ""

        if examen.nota is None:
            nota_txt = "-"
        else:
            nota_txt = nota_a_letras(examen.nota)

        anio = examen.anio_cursado

        filas.append({
            "orden": f"{indice:02d}",
            "orden_num": indice,
            "espacio": materia.nombre_materia,
            "nota": examen.nota,
            "nota_txt": (
                nota_a_letras(examen.nota)
                if examen.nota is not None else "-"
            ),
            "fecha": (
                exam.fecha_examen.strftime("%d-%m-%Y")
                if exam.fecha_examen else ""
            ),
            "fecha_examen": (
                exam.fecha_examen.isoformat()
                if exam.fecha_examen else ""
            ),
            "tipo": tipo_examen_legible(exam.tipo_examen),
            "respaldo": acta,
            "folio": folio,
            "materia_codigo": materia.codigo_materia,
            "nota_valor": examen.nota,
            "es_requisito": examen.es_requisito,
            "anio": anio if anio is not None else "",
            "anio_num": anio,
            "anio_cursado": anio,
            "anio_txt": f"{anio}°" if anio is not None else "",
            "separador": separador_materia(materia.nombre_materia),
            "separadores": separadores_fila(materia.nombre_materia),
        })

    # El plan sólo aporta avisos: ni reordena ni reemplaza el año.
    for fila, verificacion in zip(
        filas, verificar_filas(carrera, filas)
    ):
        fila["verificacion"] = verificacion
        fila["orden_plan"] = verificacion["orden_plan"]

    return filas


def contexto_analitico(dni, carrera, tipo_documento):
    """
    Contexto completo para renderizar el analítico (preview o
    documento) desde la base de datos.

    ``dni`` identifica al graduado. Se acepta también una instancia
    de Graduado para conservar la interfaz anterior.
    """

    graduado = _resolver_graduado(dni)

    registro = (
        GraduadoCarrera.objects
        .filter(
            dni_graduado=dni,
            codigo_carrera=carrera,
        )
        .first()
    )

    datos_nacimiento = (
        DatosNacimiento.objects
        .filter(dni_graduado=dni)
        .select_related("id_ciudad", "id_provincia")
        .first()
    )

    secundario = (
        Secundario.objects
        .filter(dni_graduado=dni)
        .select_related("id_ciudad", "id_provincia")
        .first()
    )

    resoluciones = _resoluciones_de_carrera(carrera)
    texto_inst, texto_minist, texto_otros = texto_resoluciones(
        resoluciones
    )

    titulo = (
        Titulo.objects
        .filter(codigo_carrera=carrera)
        .first()
    )

    fecha_egreso = (
        registro.fecha_egreso_carrera if registro else None
    )
    promedio = (
        registro.promedio_sin_aplazo if registro else None
    )

    filas = examenes_ordenados(dni, carrera)

    anio_ingreso_universidad = graduado.anio_ingreso_universidad

    return {
        "tipo_documento": tipo_documento,
        "graduado": graduado,
        "carrera": carrera,
        "registro": registro,
        "datos_nacimiento": datos_nacimiento,
        "secundario": secundario,
        "titulo": titulo,
        "resoluciones": resoluciones,
        "texto_resoluciones_institucionales": texto_inst,
        "texto_resoluciones_ministeriales": texto_minist,
        "texto_otros_instrumentos": texto_otros,
        "anio_ingreso_universidad": (
            anio_ingreso_universidad
            if anio_ingreso_universidad else ""
        ),
        # La plantilla lee «anio_ingreso_uarg»: se expone
        # explícitamente, en blanco cuando el año no está cargado.
        "anio_ingreso_uarg": (
            anio_ingreso_universidad
            if anio_ingreso_universidad is not None else ""
        ),
        "anio_ingreso_carrera": (
            registro.fecha_ingreso_carrera.year if registro else ""
        ),
        "fecha_egreso": fecha_egreso,
        "promedio_general": promedio,
        "promedio_general_str": (
            f"{promedio:.2f}".replace(".", ",")
            if promedio is not None else "-"
        ),
        "promedio_general_letras": (
            promedio_a_letras(promedio)
            if promedio is not None else ""
        ),
        "fecha_egreso_larga": fecha_larga(fecha_egreso),
        "dni_con_puntos": dni_con_puntos(graduado.dni),
        "dia_nacimiento": (
            f"{datos_nacimiento.fecha_nacimiento.day:02d}"
            if datos_nacimiento and datos_nacimiento.fecha_nacimiento
            else ""
        ),
        "mes_nacimiento": (
            datos_nacimiento.fecha_nacimiento.strftime("%m")
            if datos_nacimiento and datos_nacimiento.fecha_nacimiento
            else ""
        ),
        "anio_nacimiento": (
            anio_con_punto(datos_nacimiento.fecha_nacimiento.year)
            if datos_nacimiento and datos_nacimiento.fecha_nacimiento
            else ""
        ),
        "fecha_nacimiento_larga": fecha_nacimiento_larga(
            datos_nacimiento.fecha_nacimiento
            if datos_nacimiento else None
        ),
        "filas": filas,
        "fecha_emision_larga": fecha_larga_letras(date.today()),
        "fecha_hoy_larga": fecha_larga_letras(date.today()),
    }

def render_docx(contexto):
    """
    Genera el .docx del analítico a partir del contexto.
    Devuelve los bytes del documento.
    """

    from io import BytesIO

    from docxtpl import DocxTemplate

    tipo = contexto["tipo_documento"]

    ruta = (
        "analitico_titulo.docx"
        if tipo == "titulo"
        else "analitico_en_tramite.docx"
    )

    # Ruta absoluta basada en BASE_DIR: no depende del directorio
    # de trabajo del proceso (systemd, gunicorn o runserver).
    ruta_plantilla = settings.BASE_DIR / "plantillas" / ruta

    doc = DocxTemplate(str(ruta_plantilla))

    fecha_emision = date.today()

    mes_letras = [
        "enero", "febrero", "marzo", "abril", "mayo", "junio",
        "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
    ][fecha_emision.month - 1]

    fecha_egreso = contexto.get("fecha_egreso")

    dia_egreso_letras = (
        f"{fecha_egreso.day} de {mes_letras} "
        f"de {anio_con_punto(fecha_egreso.year)}"
        if fecha_egreso else "-"
    )

    datos = {
        "apellido": contexto["graduado"].apellido.upper(),
        "nombre": contexto["graduado"].nombre.upper(),
        "dni": contexto["dni_con_puntos"],
        "dia_nacimiento": contexto.get("dia_nacimiento", ""),
        "mes_nacimiento_letras": (
            [
                "enero", "febrero", "marzo", "abril", "mayo", "junio",
                "julio", "agosto", "septiembre", "octubre",
                "noviembre", "diciembre",
            ][
                (contexto["datos_nacimiento"].fecha_nacimiento.month - 1)
            ] if contexto["datos_nacimiento"]
            and contexto["datos_nacimiento"].fecha_nacimiento
            else ""
        ),
        "anio_nacimiento": contexto.get("anio_nacimiento", ""),
        "fecha_nacimiento_larga": contexto.get("fecha_nacimiento_larga", ""),
        "ciudad_nacimiento": (
            contexto["datos_nacimiento"].id_ciudad.nombre_ciudad
            if contexto["datos_nacimiento"]
            and contexto["datos_nacimiento"].id_ciudad
            else ""
        ),
        "provincia_nacimiento": (
            contexto["datos_nacimiento"].id_provincia.nombre_provincia
            if contexto["datos_nacimiento"]
            and contexto["datos_nacimiento"].id_provincia
            else ""
        ),
        "titulo_secundario": (
            contexto["secundario"].titulo_secundario
            if contexto["secundario"] else ""
        ),
        "nombre_secundario": (
            contexto["secundario"].nombre_secundario
            if contexto["secundario"] else ""
        ),
        "ciudad_secundario": (
            contexto["secundario"].id_ciudad.nombre_ciudad
            if contexto["secundario"]
            and contexto["secundario"].id_ciudad
            else ""
        ),
        "anio_egreso_secundario": (
            anio_con_punto(contexto["secundario"].anio_egreso_secundario)
            if contexto["secundario"]
            and contexto["secundario"].anio_egreso_secundario
            else ""
        ),
        "anio_ingreso_uarg": contexto.get("anio_ingreso_uarg", ""),
        "anio_ingreso_carrera": contexto.get("anio_ingreso_carrera", ""),
        "carrera": contexto["carrera"].nombre_carrera,
        "resoluciones_institucionales": contexto[
            "texto_resoluciones_institucionales"
        ],
        "resoluciones_ministeriales": contexto[
            "texto_resoluciones_ministeriales"
        ],
        "otros_instrumentos": contexto[
            "texto_otros_instrumentos"
        ],
        "titulo_otorgado": (
            contexto["titulo"].nombre_titulo
            if contexto["titulo"] else ""
        ),
        "promedio": contexto.get("promedio_general_str", "-"),
        "promedio_letras": contexto.get("promedio_general_letras", ""),
        "fecha_egreso_larga": dia_egreso_letras,
        "fecha_emision_larga": contexto.get("fecha_emision_larga", ""),
        "filas": [
            {
                **fila,
                "nota": fila.get("nota_txt", ""),
                # El año del plan ya viene como «1°», «2°»... en
                # ``anio_txt``. Las plantillas siguen leyendo
                # ``fila.anio`` sin necesidad de editar los .docx.
                "anio": fila.get("anio_txt", ""),
            }
            for fila in contexto["filas"]
        ],
    }

    doc.render(datos)

    buffer = BytesIO()
    doc.save(buffer)

    # Si hay LibreOffice, se verifica el límite de dos páginas y se
    # aplica una compactación extra cuando el documento se pasa.
    return asegurar_dos_paginas(buffer.getvalue())

# Genera B-Codigo/scripts/actualizacion_datosbase_oficial.sql
# Fuente: A-Documentacion/C-Construccion/datosBase/*.xlsx
# No ejecuta SQL; solo genera el script.

import os
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import date

from openpyxl import load_workbook

BASE = r"C:\Users\Usuario\Documents\eGraduados"
DATOS = os.path.join(BASE, r"A-Documentacion\C-Construccion\datosBase")
OUT = os.path.join(BASE, r"B-Codigo\scripts\actualizacion_datosbase_oficial.sql")

# Códigos que no se remapean / se preservan con reglas especiales.
CARRERAS_NO_REMAPEAR = {"046", "047", "093"}
TI_CARRERAS = [
    # codigo, nombre, id_escuela
    ("093-TI", "Título Intermedio de Enfermero", 6),
    ("069-TI", "Técnico Universitario en Análisis Químico", 1),
    ("TUGAU", "Tecnicatura Universitaria en Gestión y Administración de Universidades", 3),
]
# Plan actual de TUGAU (confirmado por usuario). No se sobreescribe con datos oficiales.
TUGAU_PLAN_ACTUAL = "TUGAUP1"
# Planes TI existentes en BD que deben preservarse aunque no estén en archivos oficiales.
PLANES_TI_PRESERVAR = ["069P2_TITULO_INTERMEDIO", "093P1_TITULO_INTERMEDIO"]


def s(v):
    if v is None:
        return ""
    return " ".join(str(v).strip().split())


def nz(v):
    t = unicodedata.normalize("NFKD", s(v))
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", t).strip().lower()


def sql(v):
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        if v.is_integer():
            return str(int(v))
        return str(v)
    return "'" + str(v).replace("\\", "\\\\").replace("'", "''") + "'"


def tup(vals):
    return "(" + ", ".join(sql(v) for v in vals) + ")"


def map_cuatrimestre(periodo):
    p = nz(periodo)
    if not p:
        return None
    p = p.replace("º", "").replace("°", "")
    if "1" in p and "cuatr" in p:
        return "1er"
    if "2" in p and "cuatr" in p:
        return "2do"
    if "anual" in p:
        return "A"
    return None


def load_xlsx(name):
    wb = load_workbook(os.path.join(DATOS, name), read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]
    rows = list(ws.iter_rows(min_row=2, values_only=True))
    wb.close()
    return rows


def main():
    carreras_rows = load_xlsx("carreras.xlsx")
    materias_rows = load_xlsx("materias.xlsx")
    planes_rows = load_xlsx("planes.xlsx")
    pm_rows = load_xlsx("planes_materias.xlsx")

    carreras = []
    seen_c = set()
    for r in carreras_rows:
        if r[0] is None:
            continue
        cod = s(r[0])
        nom = s(r[1])
        if not cod or cod in seen_c:
            continue
        seen_c.add(cod)
        carreras.append((cod, nom))

    materias = []
    seen_m = set()
    for r in materias_rows:
        if r[0] is None:
            continue
        cod = s(r[0])
        nom = s(r[1])
        if not cod or cod in seen_m:
            continue
        seen_m.add(cod)
        materias.append((cod, nom))

    planes = []
    seen_p = set()
    for r in planes_rows:
        if r[0] is None:
            continue
        car = s(r[0])
        plan = s(r[1])
        estado = s(r[4]).upper() if len(r) > 4 and r[4] is not None else ""
        if not plan or plan in seen_p:
            continue
        seen_p.add(plan)
        planes.append((plan, car, estado))

    # Dedup plan_materia por (plan,materia), conservando primer periodo no vacío
    pm_map = {}
    pm_dups = 0
    pm_orphans = []
    for r in pm_rows:
        if r[0] is None:
            continue
        car = s(r[0])
        plan = s(r[1])
        mat = s(r[2])
        per = s(r[3]) if len(r) > 3 and r[3] is not None else ""
        key = (plan, mat)
        if key in pm_map:
            pm_dups += 1
            if not pm_map[key][3] and per:
                pm_map[key] = (car, plan, mat, per)
            continue
        pm_map[key] = (car, plan, mat, per)
    pm = list(pm_map.values())

    # Validaciones de integridad del archivo
    carrera_codes = {c for c, _ in carreras}
    materia_codes = {m for m, _ in materias}
    plan_codes = {p for p, _, _ in planes}
    planes_sin_carrera = [(p, c) for p, c, e in planes if c not in carrera_codes]
    pm_sin_plan = [(p, m) for c, p, m, per in pm if p not in plan_codes]
    pm_sin_mat = [(p, m) for c, p, m, per in pm if m not in materia_codes]

    # plan vigente por carrera: estado V único
    v_by_carrera = defaultdict(list)
    for p, c, e in planes:
        if e == "V":
            v_by_carrera[c].append(p)
    plan_vigente = {c: ps[0] for c, ps in v_by_carrera.items() if len(ps) == 1}
    plan_vigente_conflictos = {c: ps for c, ps in v_by_carrera.items() if len(ps) != 1}

    # asegurar TUGAU plan actual
    if TUGAU_PLAN_ACTUAL not in plan_codes:
        planes.append((TUGAU_PLAN_ACTUAL, "TUGAU", "V"))
        plan_codes.add(TUGAU_PLAN_ACTUAL)
        plan_vigente["TUGAU"] = TUGAU_PLAN_ACTUAL
    else:
        # si existe, forzar que se preserve como actual de TUGAU
        plan_vigente["TUGAU"] = TUGAU_PLAN_ACTUAL

    L = []
    a = L.append
    a("-- =============================================================")
    a("-- Actualización BD desde insumos oficiales datosBase")
    a("-- Fuentes: carreras.xlsx, materias.xlsx, planes.xlsx, planes_materias.xlsx")
    a(f"-- Generado: {date.today().isoformat()}")
    a("-- NO EJECUTAR sin revisión. Por defecto termina en ROLLBACK.")
    a("-- =============================================================")
    a("SET NAMES utf8mb4;")
    a("SET @OLD_FOREIGN_KEY_CHECKS = @@FOREIGN_KEY_CHECKS;")
    a("SET FOREIGN_KEY_CHECKS = 1;")
    a("START TRANSACTION;")
    a("")
    a("-- -------------------------------------------------------------")
    a("-- 0) Snapshot previo (para comparar luego)")
    a("-- -------------------------------------------------------------")
    a("SELECT 'snapshot_pre_carrera' t, COUNT(*) c FROM carrera;")
    a("SELECT 'snapshot_pre_materia' t, COUNT(*) c FROM materia;")
    a("SELECT 'snapshot_pre_plan' t, COUNT(*) c FROM plan_estudios;")
    a("SELECT 'snapshot_pre_pm' t, COUNT(*) c FROM plan_estudios_materia;")
    a("")
    a("-- -------------------------------------------------------------")
    a("-- 1) Staging temporal")
    a("-- -------------------------------------------------------------")
    a("DROP TEMPORARY TABLE IF EXISTS _stg_carrera;")
    a("DROP TEMPORARY TABLE IF EXISTS _stg_materia;")
    a("DROP TEMPORARY TABLE IF EXISTS _stg_plan;")
    a("DROP TEMPORARY TABLE IF EXISTS _stg_plan_materia;")
    a("CREATE TEMPORARY TABLE _stg_carrera (codigo_carrera VARCHAR(50) PRIMARY KEY, nombre_carrera VARCHAR(150) NOT NULL) CHARACTER SET utf8mb4;")
    a("CREATE TEMPORARY TABLE _stg_materia (codigo_materia VARCHAR(50) PRIMARY KEY, nombre_materia VARCHAR(150) NOT NULL) CHARACTER SET utf8mb4;")
    a("CREATE TEMPORARY TABLE _stg_plan (codigo_plan VARCHAR(50) PRIMARY KEY, codigo_carrera VARCHAR(50) NOT NULL, estado VARCHAR(5) NULL) CHARACTER SET utf8mb4;")
    a("CREATE TEMPORARY TABLE _stg_plan_materia (codigo_plan VARCHAR(50) NOT NULL, codigo_materia VARCHAR(50) NOT NULL, periodo_dictado VARCHAR(50) NULL, cuatrimestre VARCHAR(3) NULL, PRIMARY KEY(codigo_plan,codigo_materia)) CHARACTER SET utf8mb4;")
    a("")

    def insert_batches(table, cols, rows_vals, batch=200):
        colsql = ", ".join(cols)
        for i in range(0, len(rows_vals), batch):
            chunk = rows_vals[i:i + batch]
            a(f"INSERT INTO {table} ({colsql}) VALUES")
            a(",\n".join(tup(v) for v in chunk) + ";")

    insert_batches("_stg_carrera", ["codigo_carrera", "nombre_carrera"], carreras)
    a("")
    insert_batches("_stg_materia", ["codigo_materia", "nombre_materia"], materias)
    a("")
    insert_batches("_stg_plan", ["codigo_plan", "codigo_carrera", "estado"], planes)
    a("")
    pm_vals = [(p, m, per if per else None, map_cuatrimestre(per)) for c, p, m, per in pm]
    insert_batches("_stg_plan_materia", ["codigo_plan", "codigo_materia", "periodo_dictado", "cuatrimestre"], pm_vals)
    a("")

    a("-- Reporte de calidad de staging")
    a(f"SELECT {sql(pm_dups)} AS pm_duplicados_descartados;")
    a(f"SELECT {len(planes_sin_carrera)} AS planes_sin_carrera_en_archivo;")
    a(f"SELECT {len(pm_sin_plan)} AS pm_sin_plan_en_archivo;")
    a(f"SELECT {len(pm_sin_mat)} AS pm_sin_materia_en_archivo;")
    a("")

    a("-- -------------------------------------------------------------")
    a("-- 2) Títulos intermedios y códigos obligatorios")
    a("-- -------------------------------------------------------------")
    a("INSERT INTO carrera (codigo_carrera, nombre_carrera, id_escuela) VALUES")
    a(",\n".join(tup(x) for x in TI_CARRERAS))
    a("ON DUPLICATE KEY UPDATE nombre_carrera=VALUES(nombre_carrera), id_escuela=VALUES(id_escuela);")
    a("")
    a("-- TUGAU plan actual (confirmado por usuario): preservar/asegurar")
    a("INSERT INTO plan_estudios (codigo_plan, codigo_carrera)")
    a(f"VALUES {tup((TUGAU_PLAN_ACTUAL, 'TUGAU'))}")
    a("ON DUPLICATE KEY UPDATE codigo_carrera=VALUES(codigo_carrera);")
    a("INSERT INTO detalle_plan_estudios (codigo_plan, anio, tipo, archivo, nombre_original, hash_archivo, resolucion, observaciones)")
    a(f"VALUES {tup((TUGAU_PLAN_ACTUAL, None, 'VIGENTE', None, '', '', '', 'Plan actual de TUGAU preservado por script oficial; confirmar metadatos.'))}")
    a("ON DUPLICATE KEY UPDATE observaciones=CASE WHEN observaciones IS NULL OR observaciones='' THEN VALUES(observaciones) ELSE observaciones END;")
    a("UPDATE carrera SET plan_vigente=" + sql(TUGAU_PLAN_ACTUAL) + " WHERE codigo_carrera='TUGAU';")
    a("")

    a("-- -------------------------------------------------------------")
    a("-- 3) Carreras desde archivo oficial (nombres oficiales)")
    a("--    No se borran carreras ausentes en archivo (reportar/mantener).")
    a("--    Carreras nuevas: se insertan solo si se conoce id_escuela (mapeo embebido o BD).")
    a("-- -------------------------------------------------------------")
    # id_escuela para carreras nuevas: no viene en los archivos oficiales.
    # Se dejan como TODO para revisión; no se adivina la escuela.
    a("-- Actualizar nombres de carreras existentes al nombre oficial del archivo")
    a("UPDATE carrera c JOIN _stg_carrera s ON s.codigo_carrera=c.codigo_carrera")
    a("SET c.nombre_carrera = s.nombre_carrera;")
    a("")
    a("-- Insertar carreras nuevas del archivo oficial: REQUIERE completar id_escuela antes de ejecutar.")
    a("-- Se generan comentadas para revisión/mantenimiento (reportar/mantener).")
    for cod, nom in carreras:
        a(f"-- INSERT INTO carrera (codigo_carrera, nombre_carrera, id_escuela) VALUES ({sql(cod)}, {sql(nom)}, /*TODO id_escuela*/ NULL) ON DUPLICATE KEY UPDATE nombre_carrera=VALUES(nombre_carrera);")
    a("")
    a("-- Reporte: carreras del archivo que no están en BD (pendientes de id_escuela)")
    a("SELECT s.codigo_carrera, s.nombre_carrera AS nombre_oficial")
    a("FROM _stg_carrera s LEFT JOIN carrera c ON c.codigo_carrera=s.codigo_carrera")
    a("WHERE c.codigo_carrera IS NULL ORDER BY s.codigo_carrera;")
    a("")
    a("-- Carreras en BD ausentes en archivo oficial (reportar/mantener)")
    a("SELECT c.codigo_carrera, c.nombre_carrera FROM carrera c LEFT JOIN _stg_carrera s ON s.codigo_carrera=c.codigo_carrera WHERE s.codigo_carrera IS NULL ORDER BY c.codigo_carrera;")
    a("")

    a("-- -------------------------------------------------------------")
    a("-- 4) Materias desde archivo oficial (nombres oficiales)")
    a("-- -------------------------------------------------------------")
    insert_batches_vals = []
    for cod, nom in materias:
        insert_batches_vals.append((cod, nom))
    # Use INSERT..SELECT not practical; batch inserts
    colsql = "codigo_materia, nombre_materia"
    for i in range(0, len(insert_batches_vals), 300):
        chunk = insert_batches_vals[i:i+300]
        a(f"INSERT INTO materia ({colsql}) VALUES")
        a(",\n".join(tup(v) for v in chunk))
        a("ON DUPLICATE KEY UPDATE nombre_materia=VALUES(nombre_materia);")
    a("")
    a("-- Materias en BD ausentes en oficial (reportar/mantener)")
    a("SELECT m.codigo_materia, m.nombre_materia FROM materia m LEFT JOIN _stg_materia s ON s.codigo_materia=m.codigo_materia WHERE s.codigo_materia IS NULL LIMIT 200;")
    a("")

    a("-- -------------------------------------------------------------")
    a("-- 5) Planes de estudio (solo si la carrera existe en BD)")
    a("-- -------------------------------------------------------------")
    plan_vals = [(p, c, e) for p, c, e in planes]
    for i in range(0, len(plan_vals), 300):
        chunk = plan_vals[i:i+300]
        a("INSERT INTO plan_estudios (codigo_plan, codigo_carrera)")
        a("SELECT v.codigo_plan, v.codigo_carrera FROM (")
        a("  SELECT " + " UNION ALL SELECT ".join(
            f"{sql(p)} AS codigo_plan, {sql(c)} AS codigo_carrera" for p, c, e in chunk
        ))
        a(") v JOIN carrera c ON c.codigo_carrera=v.codigo_carrera")
        a("ON DUPLICATE KEY UPDATE codigo_carrera=VALUES(codigo_carrera);")
    a("")
    a("-- Preservar planes TI existentes aunque no estén en archivo oficial")
    a("SELECT codigo_plan, codigo_carrera FROM plan_estudios WHERE codigo_plan IN ('069P2_TITULO_INTERMEDIO','093P1_TITULO_INTERMEDIO');")
    a("")

    a("-- -------------------------------------------------------------")
    a("-- 6) Detalle de planes (solo para planes que existen en BD)")
    a("-- -------------------------------------------------------------")
    for i in range(0, len(plan_vals), 300):
        chunk = plan_vals[i:i+300]
        vals = []
        for p, c, e in chunk:
            tipo = "VIGENTE" if e == "V" else "HISTORICO"
            obs = f"estado_oficial={e}" if e else "estado_oficial="
            if p == TUGAU_PLAN_ACTUAL:
                tipo = "VIGENTE"
                obs = "Plan actual de TUGAU preservado por script oficial; confirmar metadatos."
            vals.append((p, None, tipo, None, "", "", "", obs))
        a("INSERT INTO detalle_plan_estudios (codigo_plan, anio, tipo, archivo, nombre_original, hash_archivo, resolucion, observaciones)")
        a("SELECT v.codigo_plan, v.anio, v.tipo, v.archivo, v.nombre_original, v.hash_archivo, v.resolucion, v.observaciones")
        a("FROM (")
        a("  SELECT " + " UNION ALL SELECT ".join(
            f"{sql(p)} AS codigo_plan, {sql(anio)} AS anio, {sql(tipo)} AS tipo, {sql(arch)} AS archivo, {sql(nom)} AS nombre_original, {sql(h)} AS hash_archivo, {sql(res)} AS resolucion, {sql(obs)} AS observaciones"
            for p, anio, tipo, arch, nom, h, res, obs in vals
        ))
        a(") v JOIN plan_estudios p ON p.codigo_plan=v.codigo_plan")
        a("ON DUPLICATE KEY UPDATE")
        a("  tipo=CASE WHEN detalle_plan_estudios.tipo='MODIFICATORIA' THEN detalle_plan_estudios.tipo ELSE VALUES(tipo) END,")
        a("  observaciones=CASE")
        a("    WHEN detalle_plan_estudios.observaciones IS NULL OR detalle_plan_estudios.observaciones='' THEN VALUES(observaciones)")
        a("    WHEN detalle_plan_estudios.observaciones LIKE CONCAT('%',VALUES(observaciones),'%') THEN detalle_plan_estudios.observaciones")
        a("    ELSE CONCAT(detalle_plan_estudios.observaciones, ' | ', VALUES(observaciones))")
        a("  END;")
    a("")

    a("-- -------------------------------------------------------------")
    a("-- 7) Plan-Materia (deduplicado, solo si plan y materia existen en BD).")
    a("--    No pisa campos existentes con NULL.")
    a("-- -------------------------------------------------------------")
    pm_insert = [(p, m, map_cuatrimestre(per), 0) for c, p, m, per in pm]
    for i in range(0, len(pm_insert), 300):
        chunk = pm_insert[i:i+300]
        a("INSERT INTO plan_estudios_materia (codigo_plan, codigo_materia, anio_materia, cuatrimestre_materia, orden_materia, materia_requisito, id_grupo_optativo)")
        a("SELECT v.codigo_plan, v.codigo_materia, v.anio_materia, v.cuatrimestre_materia, v.orden_materia, v.materia_requisito, v.id_grupo_optativo")
        a("FROM (")
        a("  SELECT " + " UNION ALL SELECT ".join(
            f"{sql(p)} AS codigo_plan, {sql(m)} AS codigo_materia, NULL AS anio_materia, {sql(cuat)} AS cuatrimestre_materia, NULL AS orden_materia, {sql(req)} AS materia_requisito, NULL AS id_grupo_optativo"
            for p, m, cuat, req in chunk
        ))
        a(") v")
        a("JOIN plan_estudios p ON p.codigo_plan=v.codigo_plan")
        a("JOIN materia m ON m.codigo_materia=v.codigo_materia")
        a("ON DUPLICATE KEY UPDATE")
        a("  cuatrimestre_materia=COALESCE(plan_estudios_materia.cuatrimestre_materia, VALUES(cuatrimestre_materia));")
    a("")
    a("-- PM en BD ausentes en oficial (reportar/mantener)")
    a("SELECT pm.codigo_plan, pm.codigo_materia FROM plan_estudios_materia pm")
    a("LEFT JOIN _stg_plan_materia s ON s.codigo_plan=pm.codigo_plan AND s.codigo_materia=pm.codigo_materia")
    a("WHERE s.codigo_plan IS NULL LIMIT 200;")
    a("")

    a("-- -------------------------------------------------------------")
    a("-- 8) Plan vigente por carrera (estado V en oficial; único por carrera)")
    a("-- -------------------------------------------------------------")
    a("CREATE TEMPORARY TABLE _stg_vigente AS")
    a("SELECT codigo_carrera, MIN(codigo_plan) AS codigo_plan, COUNT(*) AS n")
    a("FROM _stg_plan WHERE estado='V' GROUP BY codigo_carrera;")
    a("-- Reporte conflictos/no únicos")
    a("SELECT * FROM _stg_vigente WHERE n<>1;")
    a("-- Aplicar solo cuando hay un único V y el plan pertenece a la carrera")
    a("UPDATE carrera c")
    a("JOIN _stg_vigente v ON v.codigo_carrera=c.codigo_carrera AND v.n=1")
    a("JOIN plan_estudios p ON p.codigo_plan=v.codigo_plan AND p.codigo_carrera=c.codigo_carrera")
    a("SET c.plan_vigente=p.codigo_plan")
    a("WHERE c.codigo_carrera <> 'TUGAU';")
    a("-- TUGAU: forzar plan actual confirmado")
    a("UPDATE carrera SET plan_vigente=" + sql(TUGAU_PLAN_ACTUAL) + " WHERE codigo_carrera='TUGAU';")
    a("DROP TEMPORARY TABLE IF EXISTS _stg_vigente;")
    a("")

    a("-- -------------------------------------------------------------")
    a("-- 9) Verificaciones finales (revisar antes de COMMIT)")
    a("-- -------------------------------------------------------------")
    a("SELECT 'carrera' t, COUNT(*) c FROM carrera UNION ALL SELECT 'materia',COUNT(*) FROM materia UNION ALL SELECT 'plan_estudios',COUNT(*) FROM plan_estudios UNION ALL SELECT 'plan_estudios_materia',COUNT(*) FROM plan_estudios_materia;")
    a("SELECT codigo_carrera,nombre_carrera FROM carrera WHERE codigo_carrera IN ('046','047','093','093-TI','069','069-TI','092','TUGAU') ORDER BY codigo_carrera;")
    a("SELECT codigo_plan,codigo_carrera FROM plan_estudios WHERE codigo_plan IN ('TUGAUP1','069P2_TITULO_INTERMEDIO','093P1_TITULO_INTERMEDIO') ORDER BY codigo_plan;")
    a("SELECT COUNT(*) huerfanos_plan FROM plan_estudios p LEFT JOIN carrera c ON c.codigo_carrera=p.codigo_carrera WHERE c.codigo_carrera IS NULL;")
    a("SELECT COUNT(*) huerfanos_pm_plan FROM plan_estudios_materia pm LEFT JOIN plan_estudios p ON p.codigo_plan=pm.codigo_plan WHERE p.codigo_plan IS NULL;")
    a("SELECT COUNT(*) huerfanos_pm_mat FROM plan_estudios_materia pm LEFT JOIN materia m ON m.codigo_materia=pm.codigo_materia WHERE m.codigo_materia IS NULL;")
    a("SELECT codigo_plan,codigo_materia,COUNT(*) n FROM plan_estudios_materia GROUP BY 1,2 HAVING n>1;")
    a("SELECT c.codigo_carrera,c.plan_vigente,COUNT(p.codigo_plan) planes_v FROM carrera c LEFT JOIN plan_estudios p ON p.codigo_carrera=c.codigo_carrera AND p.codigo_plan=c.plan_vigente GROUP BY 1,2 HAVING c.plan_vigente IS NOT NULL AND planes_v=0;")
    a("")
    a("-- -------------------------------------------------------------")
    a("-- 10) Cierre: por defecto ROLLBACK (revisión). Cambiar a COMMIT manualmente.")
    a("-- -------------------------------------------------------------")
    a("ROLLBACK;")
    a("-- COMMIT;")
    a("SET FOREIGN_KEY_CHECKS = @OLD_FOREIGN_KEY_CHECKS;")
    a("")

    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L))

    print("SQL generado:", OUT)
    print("carreras", len(carreras), "materias", len(materias), "planes", len(planes), "pm", len(pm), "pm_dups", pm_dups)
    print("planes_sin_carrera", len(planes_sin_carrera), "pm_sin_plan", len(pm_sin_plan), "pm_sin_mat", len(pm_sin_mat))
    print("vigentes unicos", len(plan_vigente), "vigentes conflictos", len(plan_vigente_conflictos))


if __name__ == "__main__":
    main()

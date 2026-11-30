# Planes de estudio y materias

Los planes de estudio y las materias se cargan en MySQL desde el Excel de
construcción, que reemplazó a los datos de ejemplo y al antiguo flujo de
extracción desde PDF. El nombre de las materias se normaliza **antes** de
generar el SQL; el generador sólo consume el Excel normalizado.

## Estado actual

La base local de desarrollo (`egraduados` en `127.0.0.1:3306`) tiene 27 planes
con los códigos provisorios anteriores (`069P99`, `069P98`, `072P99`,
`092P99`, `093P99`, `093P98`), 493 materias y 851 relaciones. Para migrar a
los códigos definitivos, **primero** ejecutar
`scripts/planes_estudio/renombrar_planes.sql` y **después**
`scripts/planes_estudio.sql`. Si se aplica el SQL nuevo primero, quedarían
planes duplicados con el código viejo y el nuevo, y el renombrado fallaría
por clave duplicada.

El SQL generado desde cero carga 27 planes, 27 detalles, 488 materias y 856
relaciones (verificado en MySQL con rollback, sin FK huérfanas).

`MATERIA` incluye 73 códigos sintéticos `MAT-XXXXXXXX` para nombres que no
tienen código en ninguna hoja; son estables porque se derivan del nombre
normalizado. Hay 30 nombres con más de un código real (por ejemplo
`Análisis y Diseño de Software` → `1658`, `2706`) y las filas sin código se
expanden en una instancia por código.

Las carreras sin plan vigente son `046`, `047`, `085` y `915`.

## Archivos fuente y respaldo

- Excel de origen: `..\A-Documentacion\C-Construccion\eGraduados_Construccion_PlanesEstudio.xlsx`
  (29 hojas, 856 filas de materias; no se modifica).
- Excel normalizado: `..\A-Documentacion\C-Construccion\eGraduados_Construccion_PlanesEstudio_NORMALIZADO.xlsx`
  (generado por el paso 1; es la fuente del SQL).
- Respaldo de la base anterior a la carga:
  `C:\Users\Usuario\Documents\eGraduados\backups\respaldo_antes_planes_excel_2026-11-22.sql`.

## Limpieza / reset de gestión académica

`scripts/limpiar_gestion_academica.sql` permite borrar los datos de gestión
académica sin dropear la base (por lo tanto **no hay que volver a correr
`migrate`**). En DBeaver: abrir el archivo, seleccionar todo y usar
**Execute Script** (`Alt+X`), no *Execute Statement*.

Borra, en orden de FK: `plan_estudios_materia`,
`plan_estudios_grupo_optativo`, `grupo_optativo`, `detalle_plan_estudios`,
`plan_estudios`, `analitico`, `graduado_examen`, `graduado_carrera`,
`datos_nacimiento`, `secundario`, `graduado`, `examen`, `materia`, `titulo`,
`carrera_resolucion` y `carrera`. Antes pone `CARRERA.plan_vigente` en `NULL`
para romper el ciclo con `PLAN_ESTUDIOS`.

Conserva `escuela`, `provincia`, `ciudad`, `resolucion`, `rol`, `usuario`,
`auditoria` y las tablas de Django/auth. Al final deja un `SELECT` de control
donde todas las tablas deben dar `0`. Incluye comentados los `DELETE`
opcionales de catálogos base y usuarios, por si se quiere un reset casi total.

Después de ejecutarlo hay que **restaurar las carreras** antes de cargar
`planes_estudio.sql`, porque los planes tienen FK a `CARRERA`. Se puede usar
el bloque `INSERT INTO CARRERA ...` de `scripts/gestion_academica.sql`
(no ejecutar su bloque de `ESCUELA`: las escuelas se conservaron y daría
clave duplicada), o el bloque equivalente del respaldo indicado arriba.

## Regeneración del SQL (dos pasos)

```bash
python scripts/normalizar_planes_estudio.py
python scripts/generar_planes_estudio_sql.py
```

### 1. Normalización previa

`scripts/normalizar_planes_estudio.py` lee el Excel original y escribe
`..\A-Documentacion\C-Construccion\eGraduados_Construccion_PlanesEstudio_NORMALIZADO.xlsx`
(sin tocar el original). En cada hoja:

- la columna **E** (`Nombre materia`) pasa a tener el nombre canónico;
- la columna **H** guarda `nombre_original`;
- la columna **I** guarda `nombre_normalizado` (sin acentos, caso ni
  espacios dobles).

Unifica 14 variantes que sólo diferían en acentos/caso/espacios y aplica 22
correcciones de tipeo (`Introducciónal`, `Semnario`, `Legisltación`,
`Protegias`, `Opatativa`, `Formualción`, etc.) tomadas **sólo** de
`mapas/correcciones_nombres.csv`, que es editable. Escribe
`informe_normalizacion.md` y `.csv` con las correcciones, las variantes
unificadas y los sospechosos que no se fusionan (pares `I`/`II`, etc.).

### 2. Generación del SQL

`scripts/generar_planes_estudio_sql.py` **no normaliza nombres**: lee el Excel
normalizado y falla si no existe. Escribe:

- `scripts/planes_estudio.sql`: `INSERT ... ON DUPLICATE KEY UPDATE` para
  `PLAN_ESTUDIOS`, `DETALLE_PLAN_ESTUDIOS`, `MATERIA` y
  `PLAN_ESTUDIOS_MATERIA`, dentro de una transacción. No borra ni modifica
  graduados ni exámenes, así que es re-ejecutable.
- `scripts/planes_estudio/informe_carga.md`: códigos por año, títulos
  intermedios, materias con varios códigos, códigos sintéticos y exclusiones.

El código de plan se numera **por año** dentro de cada carrera, usando el
`Índice` como ancla (si el ancla es `072P3` en 2023, el plan 2012 es `072P2`):

| Carrera | Plan | Código |
|---|---|---|
| `069` | Ingeniería Química 2008 | `069P1` |
| `069` | Ingeniería Química 2023 | `069P2` |
| `069` | Tec. en Análisis Químico 2023 | `069P2_TITULO_INTERMEDIO` |
| `072` | Lic. en Sistemas 2012 | `072P2` |
| `072` | Lic. en Sistemas 2023 | `072P3` |
| `092` | Lic. en Gest. y Adm. de Universidades 2016 | `092P1` |
| `093` | Lic. en Enfermería 2017 | `093P1` |
| `093` | Enfermero Universitario 2017 | `093P1_TITULO_INTERMEDIO` |

Los títulos intermedios comparten el código base del plan principal y se
distinguen con el sufijo `_TITULO_INTERMEDIO`; también se marca en
`DETALLE_PLAN_ESTUDIOS.observaciones`.

Mapas editables en `scripts/planes_estudio/mapas/`:

- `codigos_plan.csv`: códigos finales. Si se edita `codigo_plan` se respeta
  el valor y se marca `origen=EDITADO`; si se quiere volver a la numeración
  automática, restaurar `origen` a `ANIO`/`INDICE`/`TITULO_INTERMEDIO`.
- `titulos_intermedios.csv`: hojas que son título intermedio (por defecto
  `069- Tec Anal Quim 2023` y `093 - Enfermero 2017`).
- `alias_carreras.csv`: `TUGAU` no existe en `CARRERA`, por lo que la hoja
  `TUGAU 2014` se omite. El SQL incluye un `INSERT` opcional comentado para
  crear esa carrera; luego se completa el alias y se regenera.
- `codigos_materia.csv`: overrides `forzar`, `agregar` u `omitir` por nombre
  normalizado (vacío por defecto).

Si ya se cargaron los códigos provisorios, ejecutar
`scripts/planes_estudio/renombrar_planes.sql` **antes** que el SQL nuevo:
actualiza `CARRERA.plan_vigente`, `DETALLE_PLAN_ESTUDIOS`, `GRUPO_OPTATIVO`,
`PLAN_ESTUDIOS_GRUPO_OPTATIVO`, `PLAN_ESTUDIOS_MATERIA` y `PLAN_ESTUDIOS`
en ese orden, porque las FK de Django no tienen `ON UPDATE CASCADE`.

El respaldo indicado arriba permite volver al estado previo.

## Modelo de datos

- `DetallePlanEstudios` (OneToOne con `PlanEstudios`): año, tipo
  (`VIGENTE`/`HISTORICO`/`MODIFICATORIA`), PDF, hash, resolución y
  observaciones.
- `Carrera.plan_vigente` (OneToOne): garantiza un único plan vigente
  por carrera en MySQL.
- La UI en **Gestión Académica → Carreras** permite cambiar el plan
  vigente; al hacerlo se actualiza también `DetallePlanEstudios.tipo`.

## Analíticos y promedios

Cada fila del Lincoln se contrasta con `PlanEstudiosMateria` del plan de
la carrera (se prefiere `Carrera.plan_vigente`; si no hay vigente pero
existe un único plan cargado, se usa ese y se avisa):

- Se compara el código leído del Lincoln (numérico con 4 cifras,
  `901` → `0901`) y el nombre normalizado (sin acentos, caso ni espacios).
  El aviso muestra siempre los valores originales del certificado.
- Si el código no está en el plan, se busca la materia por nombre: una
  coincidencia exacta o muy parecida y única adopta su año y orden como
  sugerencia y avisa `codigo_distinto`. Si hay ambigüedad, se listan los
  códigos candidatos sin adoptar ninguno.
- Estados posibles: `ok`, `nombre_distinto` (el código está en el plan
  pero el nombre no), `codigo_distinto` (el nombre coincide pero el
  código no), `codigo_no_en_plan` (con sugerencias por nombre),
  `sin_codigo`, `plan_incompleto` (la fila del plan no tiene año u orden)
  y `sin_plan`.
- **Ninguna discrepancia bloquea**: se muestra en la previsualización
  (grilla editable y vista de sólo lectura) y se puede validar, generar
  y descargar el analítico igual.
- El plan **sugiere** el **Orden** y el **Año** (`orden_materia` y
  `anio_materia`, impreso como `1°`, `2°`...), no el año de calendario
  del Lincoln. Ambos campos de la grilla son editables: las posiciones y
  el año que escriba el usuario prevalecen al validar, al guardar en la
  base y al generar el `.docx`. No editar nada equivale a aceptar la
  sugerencia del plan.
- Las filas que no pudieron asociarse al plan y sin año escrito quedan
  al final con el año vacío, con su aviso correspondiente.
- `GraduadoExamen.anio_cursado` y `GraduadoExamen.orden` se reutilizan
  para guardar estos valores; no hicieron falta migraciones. La descarga
  lee de la base y ya no vuelve a aplicar el plan.

## Promedios

- **Promedio sin aplazo**: sólo aprobados (nota ≥ 6), una vez por
  materia, excluyendo equivalencias y las materias marcadas como
  requisito en el analítico.
- **Promedio con aplazo**: todas las notas (aprobadas y reprobadas),
  incluidas equivalencias con nota y materias requisito.
- El requisito es un marcado manual por fila; el plan no participa del
  cálculo de promedios.

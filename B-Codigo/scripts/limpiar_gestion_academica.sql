-- =====================================================================
-- RESET DE GESTIÓN ACADÉMICA
-- Alcance: completo (planes, materias, exámenes, graduados, títulos y
-- carreras). NO toca catálogos base ni tablas de Django/auth.
--
-- DBeaver: seleccionar todo -> Execute Script (Alt+X).
-- Si algo falla antes del COMMIT: ejecutar ROLLBACK;
--
-- IMPORTANTE: esto también borra CARRERA. Antes de cargar
-- scripts/planes_estudio.sql hay que restaurar las carreras
-- (el bloque INSERT INTO CARRERA del backup de 2026-11-22).
-- =====================================================================

START TRANSACTION;

-- 0) Romper el ciclo CARRERA <-> PLAN_ESTUDIOS
UPDATE carrera SET plan_vigente = NULL;

-- 1) Hijos de PLAN_ESTUDIOS
DELETE FROM plan_estudios_materia;
DELETE FROM plan_estudios_grupo_optativo;
DELETE FROM grupo_optativo;
DELETE FROM detalle_plan_estudios;
DELETE FROM plan_estudios;

-- 2) Graduados y tablas derivadas (antes que examen y carrera)
DELETE FROM analitico;
DELETE FROM graduado_examen;
DELETE FROM graduado_carrera;
DELETE FROM datos_nacimiento;
DELETE FROM secundario;
DELETE FROM graduado;

-- 3) Exámenes y materias
DELETE FROM examen;
DELETE FROM materia;

-- 4) Lo que referencia a CARRERA y luego CARRERA
DELETE FROM titulo;
DELETE FROM carrera_resolucion;
DELETE FROM carrera;

-- Verificación (todo debe dar 0)
SELECT 'plan_estudios' AS tabla, COUNT(*) AS n FROM plan_estudios
UNION ALL SELECT 'detalle_plan_estudios', COUNT(*) FROM detalle_plan_estudios
UNION ALL SELECT 'plan_estudios_materia', COUNT(*) FROM plan_estudios_materia
UNION ALL SELECT 'grupo_optativo', COUNT(*) FROM grupo_optativo
UNION ALL SELECT 'plan_estudios_grupo_optativo', COUNT(*) FROM plan_estudios_grupo_optativo
UNION ALL SELECT 'materia', COUNT(*) FROM materia
UNION ALL SELECT 'examen', COUNT(*) FROM examen
UNION ALL SELECT 'graduado', COUNT(*) FROM graduado
UNION ALL SELECT 'graduado_carrera', COUNT(*) FROM graduado_carrera
UNION ALL SELECT 'graduado_examen', COUNT(*) FROM graduado_examen
UNION ALL SELECT 'analitico', COUNT(*) FROM analitico
UNION ALL SELECT 'titulo', COUNT(*) FROM titulo
UNION ALL SELECT 'carrera_resolucion', COUNT(*) FROM carrera_resolucion
UNION ALL SELECT 'carrera', COUNT(*) FROM carrera;

COMMIT;

-- =====================================================================
-- OPCIONAL (NO incluido en el alcance elegido). Descomentar sólo si
-- se quiere un reset casi total; el orden ya respeta las FK:
-- DELETE FROM auditoria;
-- DELETE FROM usuario;
-- DELETE FROM rol;
-- DELETE FROM resolucion;
-- DELETE FROM ciudad;
-- DELETE FROM provincia;
-- DELETE FROM escuela;
-- =====================================================================

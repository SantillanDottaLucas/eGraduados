-- Renombrado de planes cargados con codigos anteriores/provisorios.
-- Solo hace falta si ya se habia ejecutado un SQL con los codigos viejos.
-- Editar VIEJO -> NUEVO segun codigos_plan.csv y ejecutar dentro de una transaccion.
-- Las FK de Django no usan ON UPDATE CASCADE: se actualizan primero las tablas hijas.

START TRANSACTION;

-- 069 - Ing Quimica 2023: 069P99 -> 069P2
UPDATE CARRERA SET `plan_vigente` = '069P2' WHERE `plan_vigente` = '069P99';
UPDATE DETALLE_PLAN_ESTUDIOS SET `codigo_plan` = '069P2' WHERE `codigo_plan` = '069P99';
UPDATE GRUPO_OPTATIVO SET `codigo_plan` = '069P2' WHERE `codigo_plan` = '069P99';
UPDATE PLAN_ESTUDIOS_GRUPO_OPTATIVO SET `codigo_plan` = '069P2' WHERE `codigo_plan` = '069P99';
UPDATE PLAN_ESTUDIOS_MATERIA SET `codigo_plan` = '069P2' WHERE `codigo_plan` = '069P99';
UPDATE PLAN_ESTUDIOS SET `codigo_plan` = '069P2' WHERE `codigo_plan` = '069P99';

-- 069- Tec Anal Quim 2023: 069P98 -> 069P2_TITULO_INTERMEDIO (titulo intermedio)
UPDATE CARRERA SET `plan_vigente` = '069P2_TITULO_INTERMEDIO' WHERE `plan_vigente` = '069P98';
UPDATE DETALLE_PLAN_ESTUDIOS SET `codigo_plan` = '069P2_TITULO_INTERMEDIO' WHERE `codigo_plan` = '069P98';
UPDATE GRUPO_OPTATIVO SET `codigo_plan` = '069P2_TITULO_INTERMEDIO' WHERE `codigo_plan` = '069P98';
UPDATE PLAN_ESTUDIOS_GRUPO_OPTATIVO SET `codigo_plan` = '069P2_TITULO_INTERMEDIO' WHERE `codigo_plan` = '069P98';
UPDATE PLAN_ESTUDIOS_MATERIA SET `codigo_plan` = '069P2_TITULO_INTERMEDIO' WHERE `codigo_plan` = '069P98';
UPDATE PLAN_ESTUDIOS SET `codigo_plan` = '069P2_TITULO_INTERMEDIO' WHERE `codigo_plan` = '069P98';

-- 072 - Lic. Sistemas 2012: 072P99 -> 072P2
UPDATE CARRERA SET `plan_vigente` = '072P2' WHERE `plan_vigente` = '072P99';
UPDATE DETALLE_PLAN_ESTUDIOS SET `codigo_plan` = '072P2' WHERE `codigo_plan` = '072P99';
UPDATE GRUPO_OPTATIVO SET `codigo_plan` = '072P2' WHERE `codigo_plan` = '072P99';
UPDATE PLAN_ESTUDIOS_GRUPO_OPTATIVO SET `codigo_plan` = '072P2' WHERE `codigo_plan` = '072P99';
UPDATE PLAN_ESTUDIOS_MATERIA SET `codigo_plan` = '072P2' WHERE `codigo_plan` = '072P99';
UPDATE PLAN_ESTUDIOS SET `codigo_plan` = '072P2' WHERE `codigo_plan` = '072P99';

-- 092 - Lic Gest Adm Univ 2016: 092P99 -> 092P1
UPDATE CARRERA SET `plan_vigente` = '092P1' WHERE `plan_vigente` = '092P99';
UPDATE DETALLE_PLAN_ESTUDIOS SET `codigo_plan` = '092P1' WHERE `codigo_plan` = '092P99';
UPDATE GRUPO_OPTATIVO SET `codigo_plan` = '092P1' WHERE `codigo_plan` = '092P99';
UPDATE PLAN_ESTUDIOS_GRUPO_OPTATIVO SET `codigo_plan` = '092P1' WHERE `codigo_plan` = '092P99';
UPDATE PLAN_ESTUDIOS_MATERIA SET `codigo_plan` = '092P1' WHERE `codigo_plan` = '092P99';
UPDATE PLAN_ESTUDIOS SET `codigo_plan` = '092P1' WHERE `codigo_plan` = '092P99';

-- 093 - Lic Enfermeria 2017: 093P99 -> 093P1
UPDATE CARRERA SET `plan_vigente` = '093P1' WHERE `plan_vigente` = '093P99';
UPDATE DETALLE_PLAN_ESTUDIOS SET `codigo_plan` = '093P1' WHERE `codigo_plan` = '093P99';
UPDATE GRUPO_OPTATIVO SET `codigo_plan` = '093P1' WHERE `codigo_plan` = '093P99';
UPDATE PLAN_ESTUDIOS_GRUPO_OPTATIVO SET `codigo_plan` = '093P1' WHERE `codigo_plan` = '093P99';
UPDATE PLAN_ESTUDIOS_MATERIA SET `codigo_plan` = '093P1' WHERE `codigo_plan` = '093P99';
UPDATE PLAN_ESTUDIOS SET `codigo_plan` = '093P1' WHERE `codigo_plan` = '093P99';

-- 093 - Enfermero 2017: 093P98 -> 093P1_TITULO_INTERMEDIO (titulo intermedio)
UPDATE CARRERA SET `plan_vigente` = '093P1_TITULO_INTERMEDIO' WHERE `plan_vigente` = '093P98';
UPDATE DETALLE_PLAN_ESTUDIOS SET `codigo_plan` = '093P1_TITULO_INTERMEDIO' WHERE `codigo_plan` = '093P98';
UPDATE GRUPO_OPTATIVO SET `codigo_plan` = '093P1_TITULO_INTERMEDIO' WHERE `codigo_plan` = '093P98';
UPDATE PLAN_ESTUDIOS_GRUPO_OPTATIVO SET `codigo_plan` = '093P1_TITULO_INTERMEDIO' WHERE `codigo_plan` = '093P98';
UPDATE PLAN_ESTUDIOS_MATERIA SET `codigo_plan` = '093P1_TITULO_INTERMEDIO' WHERE `codigo_plan` = '093P98';
UPDATE PLAN_ESTUDIOS SET `codigo_plan` = '093P1_TITULO_INTERMEDIO' WHERE `codigo_plan` = '093P98';

COMMIT;

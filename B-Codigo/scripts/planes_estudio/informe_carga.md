# Informe de carga de planes y materias

Generado desde el Excel normalizado por `scripts/generar_planes_estudio_sql.py`.

- Hojas de plan: 28
- Planes incluidos en el SQL: 27
- Planes de titulo intermedio: 2
- Planes con codigo editado a mano: 0
- Planes omitidos por carrera sin resolver: 1
- Materias en el catalogo: 488
- Relaciones plan-materia: 856
- Filas con codigos expandidos: 25
- Nombres con codigo sintetico: 73
- Filas duplicadas dentro de un plan (se conservo la primera): 11

## Codigos de plan por año

Numeracion `P1`, `P2`, ... por carrera. Las anclas del Indice corren la numeracion cuando el plan mas antiguo del Excel no es el P1. Los titulos intermedios comparten el codigo base y agregan _TITULO_INTERMEDIO.

| Hoja | Carrera | Anio | Codigo | Codigo anterior | Origen |
|---|---|---:|---|---|---|
| 001-Prof. Letras 2006 | 001 | 2006 | 001P7 | 001P7 | INDICE |
| 003-Prof. Historia 2000 | 003 | 2000 | 003P3 | 003P3 | INDICE |
| 004-Prof. Geografia 2006 | 004 | 2006 | 004P5 | 004P5 | INDICE |
| 016 - AdeS 2023 | 016 | 2023 | 016P6 | 016P6 | INDICE |
| 023 - IRNR 2008 | 023 | 2008 | 023P5 | 023P5 | INDICE |
| 045 - Lic. Psicopedagogia 2006 | 045 | 2006 | 045P4 | 045P4 | INDICE |
| 049- Prof. Matemática 2006 | 049 | 2006 | 049P3 | 049P3 | INDICE |
| 060 - Lic. Letras 2006 | 060 | 2006 | 060P3 | 060P3 | INDICE |
| 061-Lic. Turismo 2005 | 061 | 2005 | 061P2 | 061P2 | INDICE |
| 062- Tec. Univ. Turismo 2005 | 062 | 2005 | 062P1 | 062P1 | INDICE |
| 064 - Lic. Geografia 2006 | 064 | 2006 | 064P2 | 064P2 | INDICE |
| 069- Ing. Quimica 2008 | 069 | 2008 | 069P1 | 069P1 | ANIO |
| 069 - Ing Quimica 2023 | 069 | 2023 | 069P2 | 069P99 | INDICE |
| 069- Tec Anal Quim 2023 | 069 | 2023 | 069P2_TITULO_INTERMEDIO | 069P98 | TITULO_INTERMEDIO (de 069P2) |
| 072 - Lic. Sistemas 2012 | 072 | 2012 | 072P2 | 072P99 | ANIO |
| 072 - Lic Sistemas 2023 | 072 | 2023 | 072P3 | 072P3 | INDICE |
| 074 - Lic. Trabajo Social 2007 | 074 | 2007 | 074P1 | 074P1 | INDICE |
| 076- TUAT 2007 | 076 | 2008 | 076P1 | 076P1 | INDICE |
| 083- Ciclo Geografia 2010 | 083 | 2010 | 083P1 | 083P1 | INDICE |
| 092 - Lic Gest Adm Univ 2016 | 092 | 2016 | 092P1 | 092P99 | ANIO |
| 093 - Enfermero 2017 | 093 | 2017 | 093P1_TITULO_INTERMEDIO | 093P98 | TITULO_INTERMEDIO (de 093P1) |
| 093 - Lic Enfermeria 2017 | 093 | 2017 | 093P1 | 093P99 | ANIO |
| 096 - Lic Historia 2020 | 096 | 2020 | 096P1 | 096P1 | INDICE |
| 093 - TUGO 2001 | 912 | 2001 | 912P2 | 912P2 | INDICE |
| 913-Lic Administración 2001 | 913 | 2001 | 913P2 | 913P2 | INDICE |
| 914 - PREGO 2001 | 914 | 2001 | 914P1 | 914P1 | INDICE |
| 918 - Lic Com Social 2005 | 918 | 2005 | 918P1 | 918P1 | INDICE |

## Titulos intermedios

| Hoja | Codigo | Comparte plan con |
|---|---|---|
| 069- Tec Anal Quim 2023 | 069P2_TITULO_INTERMEDIO | 069P2 |
| 093 - Enfermero 2017 | 093P1_TITULO_INTERMEDIO | 093P1 |

## Planes omitidos (carrera no encontrada en CARRERA)

| Hoja | Carrera del Excel | Accion sugerida |
|---|---|---|
| TUGAU 2014 | TUGAU | Descomentar el INSERT opcional en `planes_estudio.sql` y completar `alias_carreras.csv` |

## Materias con varios codigos (una instancia por codigo)

| Hoja | Fila | Nombre normalizado | Codigos |
|---|---:|---|---|
| 003-Prof. Historia 2000 | 7 | teoria politica | 1064, 2525 |
| 003-Prof. Historia 2000 | 9 | economia general | 0395, 1250 |
| 003-Prof. Historia 2000 | 10 | sociologia general | 1249, 1406, 2526 |
| 003-Prof. Historia 2000 | 35 | taller de practica docente | 1294, 1502, 1616 |
| 023 - IRNR 2008 | 32 | optativa | 1611, 2293 |
| 023 - IRNR 2008 | 33 | optativa | 1611, 2293 |
| 023 - IRNR 2008 | 36 | optativa | 1611, 2293 |
| 023 - IRNR 2008 | 37 | optativa | 1611, 2293 |
| 061-Lic. Turismo 2005 | 7 | ingles i | 1384, 2301 |
| 061-Lic. Turismo 2005 | 12 | introduccion al conocimiento cientifico | 0012, 1107 |
| 061-Lic. Turismo 2005 | 13 | ingles ii | 1391, 2995 |
| 062- Tec. Univ. Turismo 2005 | 7 | ingles i | 1384, 2301 |
| 062- Tec. Univ. Turismo 2005 | 13 | introduccion al conocimiento cientifico | 0012, 1107 |
| 062- Tec. Univ. Turismo 2005 | 14 | ingles ii | 1391, 2995 |
| 062- Tec. Univ. Turismo 2005 | 19 | ingles ii | 1391, 2995 |
| 083- Ciclo Geografia 2010 | 6 | formulacion de proyectos | 0415, 14303, 2168 |
| 083- Ciclo Geografia 2010 | 8 | seminario de tesis | 1393, 1504, 1512 |
| 093 - TUGO 2001 | 3 | introduccion al conocimiento cientifico | 0012, 1107 |
| 093 - TUGO 2001 | 14 | estadistica | 1221, 1615 |
| 093 - TUGO 2001 | 17 | optativa | 1611, 2293 |
| 913-Lic Administración 2001 | 3 | introduccion al conocimiento cientifico | 0012, 1107 |
| 913-Lic Administración 2001 | 14 | estadistica | 1221, 1615 |
| 914 - PREGO 2001 | 3 | introduccion al conocimiento cientifico | 0012, 1107 |
| 914 - PREGO 2001 | 14 | estadistica | 1221, 1615 |
| 914 - PREGO 2001 | 29 | taller de practica docente | 1294, 1502, 1616 |

## Codigos sinteticos generados

| Nombre normalizado | Codigo | Nombre normalizado en Excel |
|---|---|---|
| idioma moderno | MAT-0FC4CEFA | Idioma Moderno |
| historia antigua | MAT-F4C1296B | Historia Antigua |
| procesos culturales comparados en la prehistoria | MAT-D88589F3 | Procesos Culturales Comparados en la Prehistoria |
| metodologia y tecnicas de investigacion en historia | MAT-EA1E6FFB | Metodología y Técnicas de Investigación en Historia |
| historia contemporanea | MAT-C15F9E42 | Historia Contemporanea |
| historia del siglo xx | MAT-0EBDD13E | Historia del Siglo XX |
| didactiva especial de la historia | MAT-B83E03E9 | Didáctiva Especial de la Historia |
| seminarios optativos de historia regional | MAT-61134C3F | Seminarios Optativos de Historia Regional |
| quimica biologica | MAT-2D1DFA91 | Química Biológica |
| tecnologia de gestion de las organizaciones | MAT-097FB919 | Tecnología de Gestión de las Organizaciones |
| manejo de recursos hidricos | MAT-6F7C745A | Manejo de Recursos Hídricos |
| manejo de recursos bioacuaticos | MAT-1C4D35E2 | Manejo de Recursos Bioacuáticos |
| evaluacion y manejo de pastizales | MAT-DF578164 | Evaluación y Manejo de Pastizales |
| introduccion al turismo | MAT-96EC0181 | Introducción al Turismo |
| procesos historicos | MAT-FA5A5A7C | Procesos Históricos |
| patrimonio turistico: circuitos i | MAT-8EBD2A57 | Patrimonio Turístico: Circuitos I |
| geografia | MAT-731233A0 | Geografía |
| introduccion al derecho | MAT-9C772D72 | Introducción al Derecho |
| introduccion a la economia | MAT-FDE46625 | Introducción a la Economía |
| introduccion a la estadistica | MAT-351306D8 | Introducción a la Estadística |
| servicios turisticos | MAT-1BE580A1 | Servicios Turísticos |
| parques nacionales, areas protegidas y uso publico | MAT-92844C1B | Parques Nacionales, Áreas Protegidas y Uso Público |
| etica y deontologia profesional | MAT-8C0D146B | Ética y Deontología Profesional |
| interpretacion ambiental y del patrimonio: circuitos ii | MAT-3A056345 | Interpretación Ambiental y del  Patrimonio: Circuitos II |
| aspectos politicos y socioeconomicos del turismo | MAT-C54D0B2A | Aspectos Políticos y Socioeconómicos del Turismo |
| ingles iii | MAT-45146764 | Inglés III |
| legislacion turistica, patrimonial y ambiental | MAT-1FCB75D9 | Legislación Turística, Patrimonial y Ambiental |
| geografia turistica: evaluacion del impacto ambiental | MAT-DE70A747 | Geografía Turística: Evaluación del Impacto Ambiental |
| mercadotecnia, marketing y promocion turistica | MAT-9F522C38 | Mercadotecnia, Marketing y Promoción Turística |
| practica profesional i | MAT-B1190B6D | Práctica Profesional I |
| planificacion y desarrollo turistico | MAT-1118A982 | Planificación y Desarrollo Turístico |
| ingles iv | MAT-3E78C9C4 | Inglés IV |
| teoria turistica | MAT-64500564 | Teoría Turística |
| formulacion y evaluacion de proyectos turisticos | MAT-876AD619 | Formulación y Evaluación de Proyectos Turísticos |
| conservacion de sitios culturales, arqueologicos y paleontologicos | MAT-68361F74 | Conservación de Sitios Culturales, Arqueológicos y Paleontológicos |
| conservacion de recursos naturales | MAT-667A5369 | Conservación de Recursos Naturales |
| gestion y administracion de empresas turisticas | MAT-08D7E2C4 | Gestión y Administración de Empresas Turísticas |
| politica de turismo | MAT-86C1C45F | Política de Turismo |
| practica profesional ii | MAT-AE2E8F06 | Práctica Profesional II |
| ingles v | MAT-934F9AEB | Inglés V |
| direccion general | MAT-C5E82FF9 | Dirección General |
| gestion del patrimonio cultural | MAT-30509529 | Gestión del Patrimonio Cultural |
| practica profesional iii | MAT-FFBE0096 | Práctica Profesional III |
| conservacion de los recursos turisticos | MAT-FCC61885 | Conservación de los Recursos Turísticos |
| tecnicas de ventas y atencion al cliente | MAT-E80977FC | Técnicas de ventas y Atención al Cliente |
| sistemas contables i | MAT-B9F81ABB | Sistemas Contables I |
| administracion i | MAT-BA6A83AA | Administración I |
| derecho empresarial i | MAT-DAE94936 | Derecho Empresarial I |
| comportamiento organizacional | MAT-392ADEBA | Comportamiento Organizacional |
| administracion ii | MAT-1740A006 | Administración II |
| economia i | MAT-7349A3CC | Economía I |
| calculo financiero | MAT-848E7884 | Cálculo Financiero |
| sistemas contables ii | MAT-BE477FC8 | Sistemas Contables II |
| comercializacion i | MAT-D4AE710A | Comercialización I |
| derecho empresarial ii | MAT-7C781B5F | Derecho Empresarial II |
| tecnica impositiva | MAT-1AFC45EC | Técnica Impositiva |
| seminario de gestion de organizaciones | MAT-4E88CB03 | Seminario de Gestión de Organizaciones |
| comercializacion | MAT-CB9DEDEC | Comercialización |
| economia ii | MAT-1D990E1B | Economía II |
| costos | MAT-73562DC0 | Costos |
| informatica para la gestion | MAT-66F1BD48 | Informática para la Gestión |
| gestion de operaciones | MAT-5F201158 | Gestión de Operaciones |
| administracion financiera | MAT-D80FE0BA | Administración Financiera |
| administracion de los recursos humanos | MAT-D77E6117 | Administración de los Recursos Humanos |
| modelos de decision | MAT-5D74B4C6 | Modelos de Decisión |
| comercializacion ii | MAT-4AA14948 | Comercialización II |
| administracion iii | MAT-E82B5187 | Administración III |
| optativa 4 | MAT-05C7198F | Optativa 4 |
| optativa 5 | MAT-C460F956 | Optativa 5 |
| seminario de administracion | MAT-7CF9A7AE | Seminario de Administración |
| didactica de las ciencias economicas y empresariales | MAT-A2DC6024 | Didáctica de las Ciencias Económicas y Empresariales |
| administracion de recursos humanos | MAT-1BD00CC0 | Administración de Recursos Humanos |
| seminario de gestion de las organizaciones | MAT-BE615CA6 | Seminario de Gestión de las Organizaciones |

## Conflictos de codigo con distinto nombre

- `1496`: `Geomorfología` vs `Territorios Geográficos de América`
- `1020`: `Lingüística I` vs `Liguistica I`
- `1496`: `Geomorfología` vs `Territorios Geográficos de América`
- `1530`: `Análisis Matemática I` vs `Análisis Matemático I`
- `1530`: `Análisis Matemática I` vs `Análisis Matemático I`
- `1635`: `Economía y Organización Individual` vs `Economía y Organización Industrial`
- `1530`: `Análisis Matemática I` vs `Análisis Matemático I`
- `1530`: `Análisis Matemática I` vs `Análisis Matemático I`
- `1672`: `Bases de Datos Distribuidos` vs `Bases de Datos Distribuidas`
- `1674`: `Estadística Avanzada` vs `Estadística II`
- `1675`: `Paradigmas de Lenguajes de Programación` vs `Fundamentos de Lenguajes de Programación`
- `1676`: `Sitemas de Información` vs `Sistemas de Información`
- `1394`: `Historia Social General` vs `Seminario de Pensamiento Contemporáneo`

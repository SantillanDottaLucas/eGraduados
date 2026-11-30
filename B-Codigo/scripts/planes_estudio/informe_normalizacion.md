# Informe de normalizacion de nombres de materias

Generado por `scripts/normalizar_planes_estudio.py` antes de escribir el SQL.
El Excel original no se modifica; se genera `eGraduados_Construccion_PlanesEstudio_NORMALIZADO.xlsx`.

- Filas de materias procesadas: 856
- Variantes originales: 477
- Nombres normalizados: 462
- Grupos unificados por acentos/caso/espacios: 15
- Correcciones de tipeo aplicadas: 22

## Correcciones aplicadas (mapa editable)

| Original | Corregido | Filas | Motivo |
|---|---|---:|---|
| Ciencia Universidad y Sociedad | Ciencia, Universidad y Sociedad | 4 | falta coma |
| Ciencia, Univerisdad y Sociedad | Ciencia, Universidad y Sociedad | 1 | tipeo |
| Dinámica y Control de Procesoso | Dinámica y Control de Procesos | 1 | letra sobrante |
| Formualción y Evaluación de Proyectos Turísticos | Formulación y Evaluación de Proyectos Turísticos | 1 | tipeo |
| Gestión de Proyecto de Software | Gestión de Proyectos de Software | 1 | falta plural |
| Introducciónal Conocimiento Científico | Introducción al Conocimiento Científico | 1 | falta espacio |
| Introducciónal Derecho | Introducción al Derecho | 1 | falta espacio |
| Legisltación Turística, Patrimonial y Ambiental | Legislación Turística, Patrimonial y Ambiental | 1 | tipeo |
| Mercadotecnica, Marketing y Promoción Turística | Mercadotecnia, Marketing y Promoción Turística | 1 | tipeo |
| Opatativa 2 | Optativa 2 | 1 | tipeo |
| Operaciones Unitaris III | Operaciones Unitarias III | 1 | tipeo |
| Parques Nacionales, Áreas Protegias y Uso Público | Parques Nacionales, Áreas Protegidas y Uso Público | 1 | tipeo |
| Semnario de Análisis de la Práctica Profesional | Seminario de Análisis de la Práctica Profesional | 1 | tipeo |
| Semnario de Familia | Seminario de Familia | 1 | tipeo |
| Semnario de Hardware y Redes de Datos | Seminario de Hardware y Redes de Datos | 1 | tipeo |
| Semnario de Investigación Psicopedagógica | Seminario de Investigación Psicopedagógica | 1 | tipeo |
| Semnario de Sistemas | Seminario de Sistemas | 1 | tipeo |
| Semnario de Teoría y Filosofía de la Historia | Seminario de Teoría y Filosofía de la Historia | 1 | tipeo |
| Sociología Rural y Urbana | Sociología, Rural y Urbana | 1 | falta coma |

## Variantes unificadas al mismo nombre canonico

| Nombre canonico | Variantes originales | Codigos |
|---|---|---|
| Antropología | `Antropologia` (2) / `Antropología` (2) | 2348 |
| Biogeografía | `Biogeografia` (1) / `Biogeografía` (1) | 1257 |
| Enseñanza y Curriculum | `Enseñanza y Curriculum` (3) / `Enseñanza y Currículum` (2) | 0929 |
| Estadística | `Estadistica` (3) / `Estadística` (3) | 1221, 1615 |
| Formulación de Proyectos | `Formulación de Proyectos` (4) / `Formulacion de Proyectos` (1) | 0415, 14303, 2168 |
| Historiografía Contemporanea | `Historiografía Contemporanea` (1) / `Historiografía Contemporánea` (1) | 1074 |
| Interpretación Ambiental y del  Patrimonio: Circuitos II | `Interpretación Ambiental y del  Patrimonio: Circuitos II` (1) / `Interpretación Ambiental y del Patrimonio: Circuitos II` (1) | sin codigo |
| Introducción al Conocimiento Científico | `Introducción al Conocimiento Científico` (16) / `Introducción al Conocimiento Cientifico` (3) | 0012, 1107 |
| Principios de Biotecnología | `Principios de Biotecnologia` (1) / `Principios de Biotecnología` (1) | 1628 |
| Seminario de Economía y Sociedad | `Seminario de Economia y Sociedad` (1) / `Seminario de Economía y Sociedad` (1) | 1071 |
| Seminario de Sistemas | `Seminario de Sistemas` (1) / `Seminario de sistemas` (1) | 1681 |
| Seminario de Teoría Literaria | `Seminario de Teoria Literaria` (1) / `Seminario de Teoría Literaria` (1) | 1033 |
| Sociología | `Sociología` (2) / `Sociologia` (1) | 1438 |
| Taller de Lectura y Comprensión de Textos | `Taller de Lectura y Comprensión de Textos` (1) / `Taller de lectura y Comprensión de Textos` (1) | 2142 |
| Teoría de la Geografia | `Teoría de la Geografia` (1) / `Teoría de la Geografía` (1) | 1481 |

## Sospechosos restantes (NO se fusionan automaticamente)

| Nombre A | Nombre B | Similitud |
|---|---|---:|
| Gestión de los Servicios de Enfermería I | Gestión de los Servicios de Enfermería II | 0.99 |
| Comunicación Audiovisual y Taller I | Comunicación Audiovisual y Taller II | 0.99 |
| Comunicación Radiofónica y Taller I | Comunicación Radiofónica y Taller II | 0.99 |
| Introducción al Campo de la Salud I | Introducción al Campo de la Salud II | 0.99 |
| Metodología de la Investigación I | Metodología de la Investigación II | 0.99 |
| Administración Universitaria II | Administración Universitaria III | 0.98 |
| Comunicación Gráfica y Taller I | Comunicación Gráfica y Taller II | 0.98 |
| Administración Universitaria I | Administración Universitaria II | 0.98 |
| Administración Universitaria I | Administración Universitaria IV | 0.98 |
| Investigación en Enfermería I | Investigación en Enfermería II | 0.98 |
| Literatura Latinoamericana I | Literatura Latinoamericana II | 0.98 |
| Problemática Universitaria I | Problemática Universitaria II | 0.98 |
| Teoría de la Comunicación I | Teoría de la Comunicación II | 0.98 |
| Lengua y Cultura Latinas I | Lengua y Cultura Latinas II | 0.98 |
| Clínica Psicopedagógica I | Clínica Psicopedagógica II | 0.98 |
| Sistemas de Información I | Sistemas de Información II | 0.98 |
| Taller de Integración III | Taller de Integración VIII | 0.98 |
| Taller de Integración VII | Taller de Integración VIII | 0.98 |
| Enfermería Comunitaria I | Enfermería Comunitaria II | 0.98 |
| Historia Contemporánea I | Historia Contemporánea II | 0.98 |
| Operaciones Unitarias II | Operaciones Unitarias III | 0.98 |
| Taller de Integración II | Taller de Integración III | 0.98 |
| Taller de Integración II | Taller de Integración VII | 0.98 |
| Taller de Integración VI | Taller de Integración VII | 0.98 |
| Operaciones Unitarias I | Operaciones Unitarias II | 0.98 |
| Práctica Profesional II | Práctica Profesional III | 0.98 |
| Taller de Integración I | Taller de Integración II | 0.98 |
| Taller de Integración I | Taller de Integración IV | 0.98 |
| Taller de Integración I | Taller de Integración VI | 0.98 |
| Taller de Integración IV | Taller de Integración V | 0.98 |
| Taller de Integración V | Taller de Integración VI | 0.98 |
| Análisis Matemático II | Análisis Matemático III | 0.98 |
| Literatura Argentina I | Literatura Argentina II | 0.98 |
| Práctica Profesional I | Práctica Profesional II | 0.98 |
| Sistemas de Información | Sitemas de Información | 0.98 |
| Análisis Matemático I | Análisis Matemático II | 0.98 |
| Derecho Empresarial I | Derecho Empresarial II | 0.98 |
| Historia Americana II | Historia Americana III | 0.98 |
| Literatura Española I | Literatura Española II | 0.98 |
| Ética y Deontología I | Ética y Deontología II | 0.98 |

Regla: NFKD + sin diacriticos + casefold + espacios colapsados. El nombre canonico es la variante mas frecuente (en empate, la acentuada). Los pares I/II, III, etc. se conservan como materias distintas.

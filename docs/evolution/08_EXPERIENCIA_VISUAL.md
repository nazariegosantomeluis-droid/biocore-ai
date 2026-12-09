# 08 · Experiencia visual (2026-12-09)

Pedido de Luis: «Apple-inspired experience», una revisión de diseño de producto sobre la Foundation Release, no solo
CSS. Referencia: los principios de las Human Interface Guidelines de Apple (jerarquía, armonía, consistencia;
contenido primero; agrupar por espacio y no por cajas; materiales solo para la jerarquía). La fuente de verdad visual
sigue siendo el kit de marca v1.1: tema Monitor, paleta y tokens de `app/utils/design_system.py`. Rama
`experiencia-visual`, desde `main` (PR #35).

## 1. Diagnóstico (capturas «antes» a 1440 y 768 px)

- **Todo tenía contorno:** los enlaces del menú, los sistemas, la actividad, las alertas, las puertas de Hoy y los
  mosaicos de los espacios. Ningún elemento destacaba.
- **Hoy sin protagonista:** 11 secciones seguidas; sin paciente, el mismo «No disponible · Sin paciente activo» se
  repetía 7 veces; el botón de la Ruta quedaba arriba del logo.
- **El menú lateral mezclaba funciones:** navegación, idioma, búsqueda, estado de la IA y, en seis laboratorios, la
  fuente de la señal y sus controles, lejos del trazo.
- **Ruta con dos columnas que competían:** un riel en zigzag a la derecha tan llamativo como la estación, dos filas de
  botones de radio sueltos arriba y dos botones principales iguales.
- **ECG sin jerarquía de lectura:** la FC como texto corrido y el aviso de guardado como una caja azul más pesada que el
  resultado.
- **A 768 px** las columnas no se apilaban (Streamlit apila por debajo de 640 px): columnas estrechas y textos cortados.

## 2. Dirección: «el monitor de cabecera, en calma»

- **Tres niveles de superficie, sin contornos de adorno:** la página (`fondo-pagina`), la región agrupada (`fondo-panel`,
  sin borde) y el vidrio del monitor (`fondo-vidrio`, con el anillo de Trazo), reservado a lo que el paciente muestra.
- **Una sola cosa audaz:** las lecturas del paciente en cifras grandes (estilo `lectura` del kit: Figtree, 36 px, cifras
  tabulares), con su sello y sus puntos NEWS2.
- **Navegación discreta:** lista sin contornos; la página abierta con fondo resaltado y texto en seminegrita. Debajo, un
  pie con buscar, el estado de la IA y el idioma. Ningún control de laboratorio en el menú.
- **Una acción principal por pantalla;** los desplegables como lista con separadores; los avisos sobrios (panel y barra
  del color del tipo; el tipo sigue dicho en el texto).

## 3. Lo implementado

| Pieza | Antes | Ahora |
|---|---|---|
| Menú lateral | Píldoras con contorno; controles de laboratorio debajo | Lista sin contornos; pie con buscar, IA e idioma (`bc_sidebar_tools`); ningún control de laboratorio |
| Barra de contexto | Caja con borde | Línea de estado bajo las migas de pan, con un separador; se apila a ≤ 960 px |
| Hoy | Logo grande, lema en píldora, 11 secciones, 7 vacíos | Título «Hoy» y logotipo pequeño (decisión de Luis); monitor del paciente con lecturas grandes; sin paciente, **un** vacío con «Empezar la Ruta» (acción principal) y «Abrir el gemelo»; estado por sistema en una fila sin cajas; actividad y alertas (solo con paciente); accesos rápidos en chips; «Explorar por órgano» debajo |
| Ruta | Radios sueltos, riel en zigzag a la derecha | Modo y unidad como controles segmentados; rótulo, título de la estación y «Estación N de M»; paso a paso horizontal (abierta, visitadas y pendientes con estilo distinto; el título completo en la ayuda); una columna de lectura de 820 px; Anterior a la izquierda y Siguiente a la derecha |
| Laboratorios | Fuente y controles en el menú lateral | Barra de controles arriba de la señal (`page_context`, `bc_lab_controls_*`) en ECG, EEG, EMG, HRV y Respiración; los equipos en vivo dibujan sus controles en la página (`panel`) |
| ECG (piloto) | Tira, FC como texto, caja azul | Barra de fuente segmentada; tira a todo el ancho con el desplazador debajo; FC grande (`render_metric_explained` ahora es una lectura) con sus puntos NEWS2 y, al lado, la fuente y el muestreo; aviso de guardado sobrio |
| Mosaicos de los espacios | `st.container(border=True)` | Superficie de panel sin contorno (`bc_tile_*`), título en tinta-título |
| Tablas | Se cortaban en pantallas estrechas | Se deslizan a lo ancho si no caben |

No cambió ningún cálculo, contrato del UPS, procedencia, compuerta de guardado, texto legal firmado ni `url_path`.
`twin_shell/` no se tocó (su título hereda el encabezado compartido, sin emoji, como desde la Fase 1).

## 4. Decisiones de Luis (2026-12-09)

- Hoy: «Título Hoy y logo discreto».
- Controles de los laboratorios: «Sí, junto a la señal» (el contrato de los instrumentos cambió: `PAGE.panel` ya no es
  el menú lateral; `page_context(nombre)` da la barra con clave).
- Rama nueva desde `main`.

## 5. Pruebas ajustadas (cambian de lugar o de forma, no se relajan)

- Los controles se buscan en la página (`at.main`) en vez del menú lateral: `test_fase1_t2_pulido`,
  `test_heuristicas_citadas`, `test_hrv_nonlinear`, `test_integracion_paciente`, `test_legal`,
  `test_rsa_cardiopulmonary`, `test_ups_derived_contract`, `test_validado_requiere_clave`, `test_biosensors_emg`,
  `test_biosensors_ppg_temp`, `test_ecg_hr_detector_consolidation`, `test_ecg_live_app`, `test_eeg_live`,
  `test_contencion_prueba` (el cargador se sustituye en la clase de los contenedores) y los dos dobles
  `emg_live_fake.py`/`eeg_live_fake.py`.
- La FC del ECG se lee de la lectura (`data-label="Frecuencia cardíaca"`).
- `test_navegacion_cierre_fase1`: ahora exige **ningún** control de laboratorio en el menú lateral (antes los
  inventariaba).
- `test_visual_consolidation_tanda1`: el encabezado «# Laboratorio de EEG» del menú lateral ya no existe.
- Ruta: el selector de unidad nombra el sistema («Corazón»…); «Unidad …» queda en el rótulo de la estación.
- `test_hoy_actividad_alertas`: sin paciente, un solo vacío y sin secciones vacías; con paciente, la actividad y las
  alertas (prueba nueva).

## 6. Límites y riesgos que siguen

- El apilado a ≤ 960 px, el control segmentado y el paso a paso usan `data-testid` de Streamlit (`stHorizontalBlock`,
  `stColumn`, `stRadioOption`, `stLayoutWrapper`) dentro de contenedores con clave. Si Streamlit los cambia, se ven como
  controles normales: no se rompe nada, se pierde el estilo.
- La tira de ECG conserva su escala de papel (25 mm/s, 10 mm/mV): a 1200 px de ancho mide ~180 px de alto. Hacerla
  más alta sin falsear la escala exige dos filas de 5 s o menos segundos por tira: decisión pendiente.
- «Camino del órgano» en Hoy sigue en zigzag vertical y deja espacio vacío a su izquierda.
- Los sellos del kit llevan la palabra dibujada y, al lado, la palabra en texto (accesible): se ve repetida.
- Botones y avisos con emoji siguen fuera del alcance (Fase 1). `twin_shell/` conserva su diseño.

## 7. Verificación (2026-12-09)

- `pytest tests/ -q`: **2662 aprobadas, 9 omitidas (de entorno), 0 fallos** (antes 2661: una prueba nueva de Hoy con
  paciente).
- Capturas a 1440, 1920 y 768 px de Hoy (sin y con paciente), Ruta, ECG y Laboratorios, sobre una copia del
  repositorio (la app nunca corrió contra `data/biocore_ups.db`, que no existe antes ni después).
- `git diff -- domain/` vacío; ningún `url_path` cambió (`tests/test_navegacion_cierre_fase1.py`).

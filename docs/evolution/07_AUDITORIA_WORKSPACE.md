# Auditoría y plan: Workspace (Fase 0 del brief de implementación)

**Fecha:** 2026-12-07 · **Rama:** `workspace-os` (desde `main`, 0448246) · **Brief:** `docs/CLAUDE_BIOCORE_IMPLEMENTATION_BRIEF.md`

Este documento es el entregable de la Fase 0 del brief: qué hay hoy, qué funciona, qué choca con el brief y el plan por
fases. No se cambió código funcional para escribirlo. Cada afirmación lleva una de cuatro marcas:

- **[código]** verificado leyendo o ejecutando el código de esta rama.
- **[doc]** lo dice un documento del repositorio, pero no se re-verificó en la implementación.
- **[propuesta]** lo que este plan propone.
- **[desconocido]** no se pudo comprobar.

## 1. Resumen

BIOCORE ya tiene la base que el brief pide construir, con otros nombres: una sola fuente de verdad fisiológica (el UPS)
con procedencia por valor, un paciente activo compartido entre páginas, un sistema de diseño con una sola paleta y
pruebas que vigilan la honestidad de cada pantalla. Lo que falta es sobre todo **experiencia**: no hay una barra de
contexto fija, ni migas de pan en los destinos, ni búsqueda o paleta de comandos, el paciente activo solo se ve en las
páginas de instrumentos, y los laboratorios ponen sus controles en el menú lateral (cada uno a su manera).

El brief se escribió en parte sobre el README público, que está desactualizado: menciona cuatro hubs, el motor
hemodinámico con tres escenarios y Biomarcadores, y todo eso se retiró o se reorganizó entre noviembre y diciembre.
Además pide nombres en inglés y la etiqueta «Advanced AI Operating System», que contradicen el manual de marca v1.1
(«sin AI ni OS en público», nombres descriptivos en español). La sección 7 resume esos choques.

La recomendación central: **hacer la Foundation Release dentro de Streamlit** (que ya trae atajos de teclado, diálogos
y navegación superior) y dejar la migración a React + FastAPI como una decisión aparte, para cuando la Foundation
muestre qué no se puede hacer en Streamlit. Cambiar de framework es una decisión grande (regla 7 de CLAUDE.md) y la toma
Luis.

## 2. Pila real

| Pieza | Versión | Marca |
| --- | --- | --- |
| Python | 3.13 (el de Luis: 3.13.11; este entorno: 3.13.18) | [código] |
| Streamlit | 1.67.0 (requirements: >= 1.66.1) | [código] |
| NumPy / SciPy / pandas | 2.5.3 / 1.18.1 / requirements | [código] |
| SQLAlchemy + SQLite | 2.1.9, `data/biocore_ups.db` (fuera de git) | [código] |
| Plotly | 7.1.0 (todas las gráficas interactivas) | [código] |
| Anthropic SDK, Gemini por REST | opcionales; sin clave la app funciona igual | [código] |
| React, Vite, TypeScript, FastAPI, Node en el repo | **no existen**: no hay `package.json` ni `frontend/` | [código] |
| Node en el entorno de desarrollo | 22 (solo herramientas, no es parte de la app) | [código] |

Tamaño: `app/` tiene 103 archivos de Python (~20 700 líneas); `domain/`, `src/`, `clinical/`, `educational/` y
`hardware/` suman ~30 300 líneas; `tests/` tiene 156 archivos. [código]

## 3. Arquitectura actual

### 3.1 Entrada y navegación [código]

- `streamlit run app/main.py`. `main()` arma 34 páginas con `st.navigation` (`_page_specs()`); el menú muestra solo
  cinco destinos: **Hoy, Ruta, Paciente, Biblioteca y Ajustes** (diseño T5 firmado por Luis el 2026-11-18).
- Las otras 29 páginas siguen registradas, ocultas del menú; cada una abre con el enlace «Destino › Página»
  (`_render_where_it_lives`) y su destino la enlaza (`app/supermodules/hubs.py`).
- Antes de dibujar, el aviso clínico de entrada (`legal.clickwrap_pending`) y, al final, el pie legal y el aviso de
  versión vieja.
- La esquina del menú lleva el logo de OmniCore; el resto de la marca es Biocore (kit v1.1 en `docs/marca/`).
- `nav.link(url_path, etiqueta)` es la única forma de enlazar páginas.

### 3.2 Páginas por destino [código]

| Destino | Páginas (`url_path`) |
| --- | --- |
| Hoy | `inicio` (tablero: monitoreo del paciente activo, selector de órganos, gemelo del órgano, camino del órgano, tres puertas) |
| Ruta | `ruta` (unidades Corazón, Respiración, Cerebro, Músculo e Integración) y la práctica libre: `quiz`, `caso-ciego`, `desafio-ecg`, `caso-guiado`, `cuestionarios`, `casos-simulador`, `what-if` (retirada), `detective`, `mi-sesion` |
| Paciente | `paciente`, `gemelo`, `ecg`, `multisensor`, `respiratorio`, `eeg`, `emg`, `hrv`, `biomarcadores` (retirada), `calculadoras`, `pacientes`, `comparar`, `modelo-3d` |
| Biblioteca | `biblioteca`, `temas`, `teoria`, `referencias`, `ecg-3d`, `bibliografia`, `pregunta` |
| Ajustes | `ajustes`, `terminos`, `privacidad` |

### 3.3 Flujo de datos [código]

```
Laboratorio / gemelo / escenario citado / equipo en vivo
        │  (cada valor con su Provenance al entrar)
        ▼
builder.from_digital_twin_organism()  ── DERIVED_CONTRACT (regla de la frontera)
        ▼
UPS en SQLite: ups_patients, ups_snapshots, ups_values, ups_events, ups_clinical_*
        ▼
get_composed_patient()  (solo lee: último valor de cada descriptor, arrastres con su edad)
        ▼
patient_banner.read_active_vitals()  /  ui_home._active_state()  /  narrador (contexto con procedencia)
```

- Paciente activo: un id por sesión (`st.session_state`), creado solo por el gemelo o al guardar desde un instrumento;
  `peek_active_patient_id()` nunca lo crea. [código]
- Procedencia: enum `Provenance` de 7 valores. Encaja con las categorías del brief sin crear otra fuente de verdad:

| Brief | UPS |
| --- | --- |
| measured | `SENSOR_REAL` |
| simulated | `SIMULACION` |
| reference | `REFERENCIA_CLINICA` (tipo propio, cita obligatoria) |
| derived | `DERIVADO`, `DERIVADO_ACOPLAMIENTO`, `ARRASTRE_TEMPORAL` (con origen y edad) |
| model_calculated | `MODELO_HEMODINAMICO` (hoy sin productores: el lazo cerrado se retiró) |
| unavailable | descriptor ausente + motivo en pantalla (`render_no_data`, «sin dato») |

### 3.4 Motores científicos [código salvo donde se dice]

| Motor | Estado |
| --- | --- |
| UPS, contrato de derivados, paciente compuesto, compositores, 2 reglas de acoplamiento firmadas | activo, con pruebas |
| Organismo del gemelo (NEWS2 parcial, razón FC:FR) | activo, sin valores por defecto |
| Escenarios citados (11, `src/clinical/cited_scenarios.py`) | activo |
| ECG: detector TKEO, 12 derivaciones contrastado con 438 registros de PTB-XL, de Chazal 2004 y red bayesiana en MIT-BIH | activo |
| EEG: bandas, cocientes, FOOOF; equipo en vivo por BrainFlow/LSL | activo |
| EMG: frecuencia mediana, activación (cálculo directo), Fuglevand 1993 en «Simular» | activo |
| HRV (Task Force), respiración sobre un registro real, pulso por luz (Elgendi 2013) | activo |
| Multisensor sincronizado (Moon 1999) y placa única ESP32-S3 | activo; la placa única no se ha probado en hardware real |
| Motor hemodinámico (lazo cerrado) | **retirado de la app** (2026-12-03); espera Ursino 1998 |
| Biomarcadores, «¿Qué pasa si…?» | **retiradas** (dicen por qué) |
| Narrador e IA con herramientas | activo con clave; **no verificado contra la API real** [doc: CLAUDE.md] |
| `biomedical/` (`BiomedicalReasoningEngine`) | no lo importa la app |

### 3.5 Componentes reutilizables que ya existen [código]

En `app/utils/design_system.py`: `PALETTE` (única fuente de color, tokens Monitor del kit v1.1, contraste medido en
`CONTRAST_PAIRS`), `BADGES` (procedencia en palabras), `badge_html`, `render_module_header`, `render_metric_card`,
`render_no_data` / `no_data_html`, `render_empty_state`, `render_error_state`, `render_section_header`,
`TheoryTopic` + `render_theory_topic`, `NAV_ICONS` (íconos dibujados), `inject_global_theme` (ancho máximo, medida de
párrafo, botón principal). Además: `patient_banner.render_active_patient_banner`, `evidence_passport` (pasaporte de
evidencia de siete apartados), `ecg_paper` (único dibujo de ECG), los instrumentos de `app/instruments/` y los sellos
de procedencia del Inicio (`ui_home.seal_for`).

Equivalencias con el brief: MetricCard = `render_metric_card`; ProvenanceBadge = `badge_html` / `seal_for`;
UnavailableState = `render_no_data`; EmptyState y ErrorState existen; EvidencePanel = el pasaporte de evidencia;
SignalViewer de ECG = `ecg_paper`; PageHeader = `render_module_header`.

### 3.6 Pruebas [código]

156 archivos de prueba. Además de la ciencia, vigilan la honestidad de la interfaz recorriendo las 34 páginas con
AppTest: sin inglés visible, sin «Heurística»/«demo», sin «[Sin fuente]», sin indicaciones de tratamiento sin cita,
contraste WCAG de cada par de colores, íconos de cada página, alcanzabilidad de cada sección. Resultado de la suite en
esta rama: ver §8.

### 3.7 Servicios externos [código]

- API de Anthropic y de Gemini: solo con una clave pegada en Ajustes (vive en `st.session_state`) o en el entorno.
- PhysioNet: solo herramientas y pruebas que descargan registros (`wfdb`); la app usa los registros ya extraídos.
- Puertos serie (ECG, biosensores, placa única) y BrainFlow/LSL (EEG): solo con un equipo conectado.

## 4. Problemas de experiencia observados

Capturas de la app corriendo (1440 × 900) y lectura del código:

1. **El paciente activo no está siempre a la vista.** El banner va en las 11 páginas de instrumentos y en el hub
   Paciente; Hoy tiene su propio monitoreo; la Ruta tiene su franja; Biblioteca y Ajustes no muestran nada. No hay una
   barra de contexto común (paciente, fuente, escenario, estado de la IA). [código]
2. **Los destinos no dicen dónde estás.** Las páginas ocultas tienen «Destino › Página», pero los cinco destinos no
   tienen migas de pan ni título de sección uniforme. [código]
3. **Los controles de los laboratorios viven en el menú lateral** (ECG, EEG, EMG, Respiración, biosensores): el menú
   mezcla navegación con la fuente de la señal, y cada laboratorio lo hace distinto. Los instrumentos ya saben ponerlos
   en la página (`station_context`). [código]
4. **No hay búsqueda ni paleta de comandos**: llegar a una de las 29 páginas ocultas exige saber en qué destino vive.
5. **Emoji en títulos** (39 llamadas a `render_module_header`, muchas con emoji; el corazón del ECG, 📜 y 🔒 del pie,
   🔑 y ⚙️ del menú) cuando el manual de marca pide «sin emoji». [código]
6. **«BIOCORE AI» en público** (41 apariciones en `app/`, sobre todo en los textos legales firmados) cuando el manual
   pide «Biocore» sin «AI». Los textos legales los firmó Luis: cambiarlos necesita su firma. [código]
7. **El aviso de entrada habla de «caídas de presión en escenarios de sepsis… en revisión clínica»**: después de R11 la
   presión de la sepsis ya no se calcula. Es texto legal firmado; se propone el ajuste y lo firma Luis. [código]
8. **El README está desactualizado** (cuatro hubs, motor hemodinámico activo, Biomarcadores). [código]
9. Hoy abre con la tarjeta de la Ruta arriba del logo y un bloque de marca grande: el primer vistazo no es el estado del
   paciente ni qué hacer después.

## 5. Problemas técnicos y riesgos

- `app/main.py` mezcla el armado de la navegación con 30 funciones de página (1436 líneas). Mover páginas es seguro si
  se conservan los `url_path` (las pruebas y los enlaces dependen de ellos).
- `twin_shell/` es de otra persona del equipo: la Foundation no lo toca; lo envuelve.
- El CSS global depende de selectores `.st-key-*` (estables); nada se apoya en la estructura interna del DOM de
  Streamlit, y así debe seguir.
- Streamlit no deja contraer el menú lateral desde Python: Ctrl/Cmd + B no se puede implementar sin un componente
  propio. [código: firma de la API 1.67]
- Una migración a React duplicaría la interfaz durante meses y obligaría a reescribir en JavaScript las pruebas de
  honestidad que hoy corren con AppTest.

### Lo que no debe romperse

Los 34 `url_path`; el aviso de entrada y el consentimiento D1; el paciente compuesto y la procedencia de cada valor;
las compuertas de guardado al gemelo (`CSV_SAVE_BLOCKER`, «no se guarda»); la privacidad de «Pregunta a BIOCORE» (nada
sale de la sesión; Gemini nunca recibe datos personales); los recorridos de honestidad de las pruebas; el idioma
(español por defecto, inglés solo en `inicio` con `t()`).

## 6. Lo que el brief pide y ya no aplica, o necesita otra forma

| Brief | Realidad | Propuesta |
| --- | --- | --- |
| Biomarkers Lab | retirado por decisión de Luis | no se migra; queda su página de retiro |
| Motor hemodinámico | retirado (R11) | «pendiente: Ursino 1998» donde corresponda |
| «¿Qué pasa si…?» como escenario | retirada | igual |
| Historial de aprendizaje | solo de la sesión; «Mi progreso» espera cuentas | mostrar el de la sesión y decir que no se guarda |
| Historial de BIOCORE Intelligence | la pregunta vive solo en la sesión por privacidad | historial de la sesión, sin guardar |
| Rutas `/twin`, `/research/...` | los `url_path` actuales son públicos y probados | no se cambian; se mapean (§9) |
| Exportación | existe en algunos laboratorios | solo donde ya existe |
| Ctrl/Cmd + B | Streamlit no lo permite desde Python | se declara como límite |

## 7. Choques del brief con las reglas del proyecto

1. **Framework.** El brief recomienda React + TypeScript + Vite + FastAPI. Cambiar de framework es decisión de Luis
   (regla 7). El brief mismo dice «evaluar» y «no retires Streamlit hasta que exista una alternativa comprobada».
2. **Nombres y lema.** El brief pide «Advanced AI Operating System», «BIOCORE Intelligence», «Command Center»,
   «Research & Labs». El manual de marca v1.1 (p. 7) dice: «Biocore es el único nombre propio… nombres descriptivos en
   español, en tipo oración y sin emoji… sin AI, OS ni OMEGA en público». Las pruebas exigen que no haya inglés visible.
3. **Arquitectura de información.** Los cinco espacios del brief (Command Center, Digital Twin, Research & Labs,
   Learning, Intelligence + System) reemplazarían los cinco destinos firmados en la T5 (Hoy, Ruta, Paciente, Biblioteca,
   Ajustes).
4. **Paleta.** El brief propone una paleta inicial y pide comprobar contraste antes de adoptarla. CLAUDE.md dice que el
   kit de marca v1.1 es la fuente de verdad visual y `PALETTE` copia sus tokens con el contraste medido. Decisión de
   este plan [propuesta]: se queda la del kit; los colores nuevos que haga falta (fondo de la barra de contexto, color
   de la IA) se agregan a `PALETTE` con su par de contraste medido.

## 8. Resultado de la suite en esta rama

`pytest tests/ -q` sobre `main` (0448246), antes de cualquier cambio: **2494 aprobadas, 9 omitidas, 0 fallas** en
7 min 50 s [código]. Las omitidas son de entorno (red a PhysioNet, pseudo-terminal). La base de desarrollo no se tocó.

## 9. Mapa de destinos: hoy y propuesta

La propuesta conserva todos los `url_path` y cambia lo que se ve: nombres de los espacios, barra de contexto, migas de
pan y paleta de comandos. Los nombres en español de la columna central son la propuesta; los del brief van al lado.

| Espacio (brief) | Nombre propuesto | Páginas que reúne | Destino de hoy |
| --- | --- | --- | --- |
| Command Center | Hoy | `inicio` | Hoy |
| Digital Twin | Paciente | `paciente`, `gemelo`, `pacientes`, `comparar`, `modelo-3d` | Paciente |
| Research & Labs | Laboratorios | `ecg`, `eeg`, `emg`, `hrv`, `respiratorio`, `multisensor`, `calculadoras` | Paciente |
| Learning | Ruta y Biblioteca | `ruta` y su práctica libre; `biblioteca`, `temas`, `teoria`, `referencias`, `ecg-3d`, `bibliografia` | Ruta, Biblioteca |
| Intelligence | Pregunta a Biocore | `pregunta` | Biblioteca |
| System | Ajustes | `ajustes`, `terminos`, `privacidad` y un diagnóstico nuevo del sistema | Ajustes |

## 10. Plan por fases

Cada fase termina con la suite completa verde, un recorrido con AppTest de las 34 páginas, capturas de la app corriendo
y su entrada en el CHANGELOG. Ninguna fase cambia un cálculo científico; si una prueba científica cambia de resultado,
la fase no se cierra.

**Fase 0 · Auditoría** (este documento). Sin cambios de código.

**Fase 1 · Foundation Release** (dentro de Streamlit) [propuesta]
1. *Tokens:* los colores que falten se agregan a `PALETTE` con su par de contraste; espaciado y tipografía como
   constantes del sistema de diseño.
2. *Barra de contexto* fija arriba de cada página: paciente activo (id corto), FC/FR/SpO₂ con su procedencia o
   «sin dato», fuente activa, estado de la IA. Lee `read_active_vitals()`: no calcula nada. Reemplaza al banner de las
   11 páginas sin cambiar lo que dice.
3. *Migas de pan* uniformes en todas las páginas («Espacio › Página»), incluidos los destinos.
4. *Paleta de comandos* con Ctrl/Cmd + K (`st.button(shortcut=…)` + `st.dialog`): busca entre las 34 páginas por
   nombre y descripción y abre la elegida. Sin páginas retiradas.
5. *Menú:* los espacios con sus nombres (los de la decisión de Luis), el estado del sistema abajo (IA, versión).
6. *Hoy como centro de mando:* el estado del paciente activo por dominio (cardiovascular, respiratorio, neurológico,
   muscular), cada valor con unidad y procedencia o el motivo de «sin dato»; lo último guardado; accesos a los
   laboratorios; nada decorativo.
7. *Diagnóstico del sistema* en Ajustes: versión del código, base de datos, IA, puertos y equipos detectados, todo
   leído en el momento.
8. Pruebas nuevas: la barra en las 34 páginas, cambiar de paciente no deja datos del anterior, la paleta abre cada
   página, los estados «sin dato».

**Fase 2 · Laboratorios con una estructura común** [propuesta]: encabezado, fuente de la señal en la página (no en el
menú), trazo, resultados, «Cómo se calcula», límites. Empezando por ECG. Mismos cálculos, mismas compuertas.

**Fase 3 · Gemelo y paciente** [propuesta]: línea de tiempo del paciente (los snapshots del UPS ya la contienen),
órganos y escenarios en un mismo espacio. Coordinado con quien lleva `twin_shell/`.

**Fase 4 · Aprendizaje y Pregunta a Biocore** [propuesta]: continuidad Ruta ↔ paciente; «Pregunta a Biocore» con el
contexto del paciente activo visible, las herramientas que usó y el estado real del servicio.

**Fase 5 · Endurecimiento** [propuesta]: accesibilidad, tiempos de carga, ancho de 768 a 1440 px, documentación
(README al día).

**Decisión aparte: React + FastAPI.** Si después de la Fase 1 hay algo que Streamlit no puede dar (por ejemplo, contraer
el menú con el teclado, una paleta con resultados en vivo, gráficas que se actualicen sin recargar la página), se
evalúa una capa FastAPI sobre los motores de Python y un frontend React para esas pantallas, con su propio plan.

Plazo: no se promete. Se mide al cerrar la Fase 1.

## 11. Decisiones de Luis (2026-12-07)

1. **Framework:** «Dentro de Streamlit». La Foundation Release se construye en la app actual; React + FastAPI se evalúa
   después, con lo que la Foundation muestre que falta.
2. **Espacios del menú:** «Los del brief, en español»: **Hoy · Paciente · Laboratorios · Ruta · Biblioteca · Pregunta a
   Biocore · Ajustes**. Reemplaza los cinco destinos de la T5. Mismas páginas y mismas direcciones; se agrega la
   dirección `laboratorios` (el espacio nuevo).

Decisiones de este plan dentro de lo firmado [propuesta, sin objeción]: la paleta se queda la del kit de marca v1.1;
los textos legales firmados (que dicen «BIOCORE AI» y hablan de la presión de la sepsis) no se tocan sin la firma de
Luis: el ajuste propuesto va aparte.

## 12. Estado de la Fase 1 (2026-12-07)

| Pieza del plan | Estado |
| --- | --- |
| Siete espacios en el menú, migas «Espacio › Página» | hecho (`app/shell/spaces.py`) |
| Barra de contexto en todas las páginas menos Hoy y la Ruta (tienen su propio contexto) | hecho (`app/shell/context_bar.py`); no es fija al bajar (límite de Streamlit, comprobado) |
| Paleta de comandos Ctrl/Cmd + K | hecho (`app/shell/palette.py`); el cursor no entra solo al campo (Streamlit no tiene `autofocus`) |
| Diagnóstico del sistema | hecho (`app/shell/system.py`, página `sistema`) |
| Hoy: estado por sistema y accesos rápidos | hecho (`ui_home.systems_html`, `_render_quick_access`) |
| Tokens de espaciado y tipografía | hecho en el cierre (§13): `SPACE`, `RADIUS`, `TYPE`, `FONT_*`, `RING` |
| Hoy: actividad reciente y alertas del UPS | hecho en el cierre (§13) |
| Títulos y menú sin emoji (manual de marca) | hecho en el cierre (§13), salvo `twin_shell/` (de otra persona del equipo) |
| Ctrl/Cmd + B para contraer el menú | no se puede desde Streamlit; queda declarado |

## 13. Cierre de la Fase 1 (2026-12-07/08)

Pedido de Luis: cerrar la Fase 1 sin rediseñar, con prioridad en el sistema de diseño y en quitar los emoji.

**A. Tokens del kit v1.1** (`app/utils/design_system.py`, copia de `docs/marca/.../03-Color/biocore-tokens.json`):
`SPACE` (esp-4 … esp-64), `RADIUS` (radio-8, 10, 12, 14, 18 y píldora, cada uno con su uso), `TYPE` (los 15
estilos del kit: tamaño, interlineado, peso, tracking y familia) con `type_css(nombre)`, `FONT_TITLE`/`FONT_TEXT`,
`RING` (el anillo interior: «Biocore es plano, sin sombras proyectadas») y `rgba(color, alfa)` para los fondos
translúcidos. Los componentes compartidos (`render_module_header`, `render_section_header`, `badge_html`,
`render_validation_marker`, `render_empty_state`, `render_no_data`, `render_error_state`, la tarjeta de métrica, el
aviso de IA apagada) y el CSS global solo usan esos valores. Cambios visibles, todos del manual: títulos de cada
página con la escala del kit (h1 36 px … h6 14 px) y en tinta-título; botones y campos con radio 10 (eran píldora;
`baseRadius = "0.625rem"` en `config.toml`); sellos de procedencia a 12 px (`chip`); largo de línea 72 caracteres (era
75); sin `text-transform: uppercase` (estilo oración); la tarjeta de Hoy ya no proyecta sombra al pasar el cursor
(anillo de Trazo); la caja de error usa el rojo de `PALETTE` (antes un rojo que ya no existía) y un triángulo en vez
del emoji. Ningún color nuevo: el único token agregado es `PALETTE.VIDRIO` (`fondo-vidrio` del kit, ya usado a mano).

**B. Sin emoji en títulos y navegación.** `render_module_header` dibuja el ícono del kit de la página que se está
dibujando (el mismo del menú, `NAV_ICONS`; `main()` guarda la página en `CURRENT_PAGE_KEY`) en su recuadro de radio 12
con el anillo, y ya no dibuja el `icon=` que le pasen: así el h1 del gemelo pierde su emoji sin tocar `twin_shell/`. Se
quitaron los emoji de los `icon=` de los encabezados de módulo y de los enlaces entre páginas, y de los desplegables,
las pestañas, los encabezados de Markdown y el estado de la IA en el menú; los encabezados en mayúsculas o con mayúscula inicial en cada palabra pasaron a estilo
oración, y «Academia BIOCORE AI» a «Academia». Los textos legales firmados no cambiaron (solo perdieron el emoji del
ícono sus enlaces del pie y sus encabezados, que no son parte del texto firmado).

Fuera de esta tanda, a propósito: los botones, los avisos y el texto corrido con emoji (no son títulos ni navegación;
p. ej. «💾 Guardar estado al gemelo», que varias pruebas usan para pulsarlo), y todo `twin_shell/` («Digital Twin OS»,
sus encabezados y tarjetas).

**C. Hoy.** Debajo de «Estado por sistema», dos piezas que solo leen el UPS:
«Actividad reciente» (`ui_home.recent_activity`/`activity_html`: los últimos 5 guardados del paciente activo, del más
nuevo al más viejo, con su edad, hasta tres valores por su nombre en español y cuántos más, y su procedencia con sello;
marca las copias para una regla de acoplamiento; nunca el `source_detail` crudo) y «Alertas y estado del UPS»
(`alerts_html`: los eventos del paciente compuesto con su severidad en palabra y color, su descripción citada, su sello
y su edad; sin eventos, «Sin alertas» con los dos eventos que el UPS sabe emitir (`EVENT_RULE_ES`, una entrada por
`EventType`) y «Que no haya alertas no es una evaluación clínica»; y cuántos valores del paciente hay de cada
procedencia, con los de un guardado anterior aparte). Dos consultas acotadas; el paciente compuesto se lee una sola vez
para «Estado por sistema» y las alertas.

**D. Navegación.** Revisado: las 36 direcciones siguen (las de antes más `laboratorios` y `sistema`); cada página está
en uno de los siete espacios; todo enlace del código va a una página registrada y no retirada. Hallazgo que pide
decisión (no se cambió): seis laboratorios dibujan la fuente de la señal y sus controles en el menú lateral, debajo de
la navegación (ECG, Fusión de sensores, Respiración, EEG, EMG y Variabilidad cardiaca: `PAGE.panel` de
`app/instruments/base.py` es el menú lateral). Llevarlos a un panel «Fuente» arriba de cada página es un cambio de una
línea en el contrato de los instrumentos más el ajuste de las pruebas que los buscan en el menú; queda inventariado en
`tests/test_navegacion_cierre_fase1.py` (`SIDEBAR_LAB_CONTROLS`) para que ninguno nuevo llegue sin decidirlo.

**Límites de Streamlit que siguen:** la barra de contexto no puede quedar fija al bajar; la paleta no pone el cursor
en el campo al abrirse; no hay Ctrl/Cmd + B para contraer el menú; el texto corrido conserva el tamaño de Streamlit
(16 px = `cuerpo`) porque un tamaño en cada `p` cambiaría también rótulos, pestañas y leyendas.

**Pruebas nuevas:** `tests/test_tokens_marca_v11.py` (los tokens contra el JSON del kit; componentes y CSS global sin
valores fuera de la escala, sin sombras proyectadas, sin colores fuera de `PALETTE`, sin mayúsculas forzadas),
`tests/test_sin_emoji_titulos.py` (recorre las páginas, salvo las de `twin_shell/`),
`tests/test_hoy_actividad_alertas.py` y `tests/test_navegacion_cierre_fase1.py`. Ajustadas (más estrictas o por el
texto nuevo): `test_pulido_profesional.py` (72 caracteres) y `test_cierre_pulido.py` (encabezado sin emoji).

**Resultado (2026-12-08):** `pytest tests/ -q` = 2661 aprobadas, 9 omitidas (de entorno), 0 fallos. Sin
`data/biocore_ups.db` antes ni después (la suite usa una base temporal; las capturas de pantalla corrieron sobre una
copia del repositorio). `domain/` sin cambios (la guardia `test_ups_builder_schema_and_engine_untouched` pasó).

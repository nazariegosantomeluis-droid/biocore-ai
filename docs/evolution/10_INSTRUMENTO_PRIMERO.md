# 10 · Instrumento primero (2026-12-23)

Pedido de Luis (2026-12-23): «mejora la UI/UX y front end de la plataforma para que se vea y se sienta lo mejor
posible, investiga para hacer esto». Se le presentaron tres caminos (A pulido, B instrumento primero, C componentes
propios en HTML) y eligió: «El B primero, en cuanto termine vamos por el A y luego el C». Rama
`evolucion/ui-instrumento-primero`, desde `main`.

La fuente de verdad visual sigue siendo el kit de marca v1.1 (tema Papel, `app/utils/design_system.py`). Este documento
no cambia colores, letras, radios ni textos firmados.

## 1. Diagnóstico medido (2026-12-23, `main` = 20264e7)

Capturas a 1440 × 900 (la primera pantalla de una laptop) y 390 × 844 (celular), con la app sobre una base temporal.

| Página | Dónde empieza la señal (1440 × 900) | Qué hay antes |
|---|---|---|
| ECG | ~940 px (celular); en escritorio, debajo de la barra de fuente | Título, nota de validación, pestañas, fuente con 6 opciones en lista vertical |
| EEG | 999 px | Título, subtítulo, pestañas, «Vista Clínica», fuente, un párrafo de 8 líneas sobre el registro |
| EMG | sin señal | Fuente, «fs», «Duración» y el cargador de CSV; el vacío dice qué falta, pero no es la acción principal |
| Variabilidad cardiaca | 1597 px, y es el espectro: la serie RR no se dibuja | Cuatro deslizadores a todo el ancho (~500 px) y tres lecturas apiladas |
| Respiración | 1374 px | Título del registro, párrafo de procedencia y tres lecturas con la cita completa dentro |

En **ningún** laboratorio la señal aparece en la primera pantalla de escritorio (0 %). Además, en todo el marco:

- Una franja vacía de ~110 px sobre el contenido (la cabecera de Streamlit), que en el celular ocupa el 13 % de la
  pantalla.
- En los mosaicos de Paciente y Laboratorios el ícono tapa la primera letra del título.
- El ícono de enlace de los encabezados se ve en el celular.
- Los espacios son mosaicos idénticos: un laboratorio, un equipo en vivo y una calculadora pesan lo mismo.
- En la Ruta, a 390 px, la franja fija de abajo tapa el final de la estación.

## 2. Enfoques considerados

- **A. Pulido:** arreglar los defectos y compactar. Rápido, pero la señal seguiría fuera de la primera pantalla.
- **B. Instrumento primero (elegido):** cada laboratorio se reordena como un instrumento de banco: controles compactos,
  la señal a todo el ancho y alta, las lecturas en una fila y las explicaciones plegadas. Los espacios dejan de ser
  mosaicos idénticos. Todo en Streamlit, con los tokens del kit.
- **C. Componentes propios en HTML:** más control y movimiento, pero rompe pruebas de interfaz y duplica el
  mantenimiento. Va después, por decisión de Luis.

## 3. La composición de un laboratorio

```
┌ Laboratorios › ECG ─────────────────── línea de estado (paciente · fuente · IA) ┐
│ Laboratorio de ECG                                     (título, una línea abajo) │
│ [Fuente: Simulación | CSV | MIT-BIH | PTB-XL | Placa | Paciente]  [FC 72 ──●──] │
│ ┌──────────────────────────────────────────────────────────────────────────────┐ │
│ │                 LA SEÑAL: a todo el ancho, ≥ 40 % de la pantalla              │ │
│ └──────────────────────────────────────────────────────────────────────────────┘ │
│ 72 lpm  ·  NEWS2 0 puntos          Fuente · muestreo · procedencia (una línea)   │
│ ▸ Sobre este registro   ▸ Cómo se calcula   ▸ Guardar al gemelo   ▸ Teoría       │
└──────────────────────────────────────────────────────────────────────────────────┘
```

Reglas:

1. **Arriba, solo lo que cambia la señal:** la fuente y sus controles en la barra `bc_lab_controls_*`; los deslizadores
   en columnas, no uno por fila.
2. **La señal es lo más grande de la página** y aparece en la primera pantalla a 1440 × 900.
3. **Las lecturas en una fila,** cifra grande con su unidad y su insignia; la cita completa va en una línea debajo, no
   dentro de la cifra.
4. **Lo demás se pliega,** sin borrar nada: la procedencia larga del registro, «Cómo se calcula», la explicación de la
   compuerta de guardado y la teoría. Ningún texto cambia de palabras; cambia de lugar.

Por laboratorio:

- **ECG:** la tira de 10 s pasa a **dos filas de 5 s** en el mismo papel (25 mm/s, 10 mm/mV, una sola proporción):
  dobla la altura sin falsear la escala. Era la decisión pendiente del §6 de `08_EXPERIENCIA_VISUAL.md`. La
  explicación de la compuerta de guardado se pliega bajo el botón.
- **EEG:** el párrafo del registro se pliega en «Sobre este registro», debajo de la señal; las señales a todo el ancho y
  las métricas en una fila debajo.
- **Variabilidad cardiaca:** los cuatro deslizadores en dos columnas; arriba de las lecturas, el **tacograma** (la serie
  RR que ya se calcula, dibujada: intervalo RR contra tiempo). No se calcula nada nuevo.
- **Respiración:** la señal antes de las lecturas; la procedencia plegada; las citas debajo de la fila de lecturas.
- **EMG:** sin registro real, el vacío es la pantalla: el cargador de CSV y «Sensor en vivo» como las dos acciones; los
  controles de muestreo y duración solo aparecen cuando hay una señal que analizar.

## 4. Los espacios

- **Laboratorios:** una lista con jerarquía. «Señales del cuerpo» en filas grandes: ícono, nombre, qué mide y, donde hay
  un registro real en el repositorio (ECG: PTB s0010; EEG: CAP n16; Respiración: drive02), una miniatura de ese registro
  con su nombre. Sin miniatura donde no hay registro real (EMG, Variabilidad cardiaca): nunca una onda inventada.
  «Equipos en vivo» y «Cálculo clínico» en filas compactas.
- **Paciente, Biblioteca, Práctica libre y Ajustes:** la misma fila compacta (ícono a la izquierda, nombre y
  descripción), en dos columnas en escritorio y una en el celular.

## 5. Marco común

- Sin la franja vacía de arriba; la cabecera de Streamlit queda transparente y su espacio se reduce.
- Sin el ícono de enlace en los encabezados.
- En la Ruta, la estación deja abajo el alto de la franja fija.

## 6. Hoy

- «Estado por sistema» dice «sin dato» una vez por fila.
- Los accesos rápidos y «Explorar por órgano» comparten el mismo estilo de chip.

## 7. Criterios de aceptación

1. A 1440 × 900, en ECG, EEG, Variabilidad cardiaca y Respiración la señal empieza en la primera pantalla y ocupa al
   menos el 40 % de su alto, o lo que quede debajo de los controles si el alto restante es menor (se mide con
   `medir.py` y se anota).
2. A 390 × 844 la señal aparece antes del primer desplazamiento completo (antes de 1.5 pantallas).
3. Sin desplazamiento horizontal a 390 px en ninguna página medida.
4. Ningún color, letra, radio ni sombra fuera del kit: `tests/test_tokens_marca_v11.py`, `test_tema_papel.py` y
   `test_fase1_t1_diseno.py` siguen pasando.
5. Ningún texto firmado ni legal cambia; ningún cálculo, compuerta de guardado, procedencia ni `url_path` cambia.
   `git diff -- domain/ src/ clinical/` vacío.
6. La suite completa pasa sin relajar pruebas: si una prueba buscaba un elemento en otro lugar, se mueve la búsqueda,
   no se borra la comprobación, y se anota aquí.
7. Capturas de antes y después de cada página tocada, a los dos tamaños.

## 8. Fuera de alcance

- `twin_shell/` (Gemelo digital y Casos del simulador): es de otra persona del equipo.
- El logo de OmniCore en fondo claro (pendiente de José Miguel) y «BIOCORE AI» en el pie y el aviso de entrada (textos
  legales firmados, decisión K8).
- Nuevos colores para los canales del EEG.

## 9. Lo que se hizo (2026-12-24)

Medido con la app sobre una base temporal (`medir.py`, Playwright, sin red a PhysioNet).

| Página | Antes: inicio de la señal (1440 × 900) | Después | Después (390 × 844) |
|---|---|---|---|
| ECG | 661 px, 173 px de alto | 621 px, 551 px de alto (dos filas de 5 s) | 903 px |
| EEG | 999 px | 749 px | 980 px |
| Variabilidad cardiaca | 1597 px (el espectro; la serie RR no se dibujaba) | 756 px (la serie RR) | 1259 px |
| Respiración | 1374 px | 676 px | 871 px |
| EMG | sin señal (no hay registro real) | sin señal; cada fuente con sus controles | — |

- Criterio 1: en los cuatro laboratorios con señal, la señal empieza en la primera pantalla y llena lo que queda
  debajo de los controles (31 %, 17 %, 16 % y 25 % de la pantalla). No llega al 40 % porque arriba siguen el título,
  la línea de estado, la nota de validación y los controles. Bajar eso es parte del camino A.
- Criterio 2: en el celular la señal empieza antes de 1.5 pantallas (1266 px) en los cuatro.
- Criterio 3: ninguna página medida se desliza a lo ancho a 390 px.
- Criterios 4–6: la suite completa pasa (2720 aprobadas, 9 omitidas de entorno, 0 fallos). `git diff` vacío en
  `domain/`, `src/`, `clinical/`, `twin_shell/` y los textos legales.
- Pruebas que cambiaron de lugar: `test_rsa_cardiopulmonary` y `test_visual_migration_main_inline` leen la cifra
  después del `<span class='bc-metric-value'>` nuevo.

Decisiones tomadas en la ejecución:

- La variabilidad cardiaca pone su serie RR en una pestaña nueva, «Serie RR», la primera, y las pestañas suben arriba
  de las lecturas. Así respeta la regla de la tanda 2 de la fase 1 (≤ 5 paneles al abrir) y la señal queda bajo los
  controles.
- Los canales del EEG en una sola tinta del kit (`ACCENT_ON_DARK`), en vez de la paleta por omisión de Plotly.
- El cargador del CSV de EMG sigue debajo de la barra de controles (las pruebas lo sustituyen como `st.file_uploader`).
- La palabra de cada sello de procedencia, solo para el lector de pantalla: el sello ya la dibuja (§6 de
  `08_EXPERIENCIA_VISUAL.md`).
- La franja de la Ruta ya dejaba su espacio al final (`bc-franja-space`); no se cambió.
- Pendientes: las pastillas de «Explorar por órgano» (solo aparecen con paciente), el logo de OmniCore en fondo claro y
  «BIOCORE AI» en el pie (K8).

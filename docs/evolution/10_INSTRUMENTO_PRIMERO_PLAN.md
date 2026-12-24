# Instrumento primero: plan de implementación

> **Para quien lo ejecute:** se ejecuta tarea por tarea (superpowers:executing-plans). Pasos con casillas (`- [ ]`).

**Meta:** que en cada laboratorio la señal sea lo primero y lo más grande, y que los espacios tengan jerarquía, sin
cambiar ningún cálculo, texto firmado ni `url_path`.

**Arquitectura:** casi todo es CSS con selectores de contenedores con clave (`.st-key-*`) en
`inject_global_theme()`, más cambios de ORDEN en las páginas que componen los instrumentos. Dos piezas nuevas de
Python: el papel ECG en filas y la fila de los espacios con miniatura de registro real.

**Tecnología:** Streamlit 1.67–1.68, Plotly, pytest con `streamlit.testing.v1.AppTest`, Playwright para medir.

**Diseño:** `docs/evolution/10_INSTRUMENTO_PRIMERO.md` (léelo junto con este plan).

## Restricciones globales

- Colores, letras, radios y sombras solo de `PALETTE`, `TYPE`, `RADIUS`, `SPACE`, `RING` (`design_system.py`).
- Ningún texto firmado ni legal cambia de palabras; se puede mover de lugar o plegar.
- `git diff -- domain/ src/ clinical/ app/supermodules/twin_shell/` vacío.
- Ninguna prueba se relaja: si busca algo que cambió de lugar, se cambia dónde busca y se anota en el §9 del diseño.
- Archivos CRLF conservan CRLF. UI y comentarios en español.
- Commits a nombre de Luis Nazariego Santome, sin atribución a Claude.

## Foco de revisión

1. Una fuente sin señal (EMG sin CSV, PTB-XL sin red): el vacío debe seguir diciendo qué falta y la página no debe
   quedar con huecos de la cuadrícula de controles.
2. Una estación de la Ruta monta los mismos instrumentos: los cambios de orden no deben romper `station_context`.
3. El papel ECG en dos filas debe conservar la proporción 0.04 s = 0.1 mV y el pulso de calibración en cada fila.
4. A 390 px, la cuadrícula de controles y la fila de lecturas pasan a una columna sin desplazamiento horizontal.
5. Las tarjetas de métrica conservan `data-label`, `data-value`, `<strong>Etiqueta</strong>: ` y el borde izquierdo
   que leen las pruebas y el exporte.

---

### Tarea 1: Marco común

**Archivos:** `app/utils/design_system.py` (`inject_global_theme`), `app/supermodules/hubs.py` (`_card`),
prueba nueva `tests/test_instrumento_primero.py`.

- [ ] Prueba `test_global_css_hides_heading_anchors_and_header_band`: el CSS de `inject_global_theme` (capturado con
  `AppTest.from_function`) contiene `[data-testid="stHeaderActionElements"]` con `display: none` y una regla para
  `[data-testid="stMainBlockContainer"]` con `padding-top`.
- [ ] Prueba `test_hub_tile_icon_is_not_a_separate_markdown`: `_card` dibuja el ícono y el título en un solo bloque
  (ningún `st.markdown` que contenga solo `<img class='bc-hub-icon'`).
- [ ] Correr y ver que fallan. Implementar: cabecera transparente y `padding-top` del contenedor principal de 6rem a
  `SPACE.L` + alto de la cabecera; anclas ocultas; en la Ruta, `padding-bottom` del contenido = alto de `.bc-franja`.
- [ ] Medir con `medir.py`: `content_top` baja de ~106 px a ≤ 64 px. Capturar Paciente y Laboratorios: el ícono ya no
  tapa el título.

### Tarea 2: Tarjeta de métrica legible

**Archivos:** `app/utils/design_system.py` (`_metric_card_markup` y CSS `.biocore-metric`).

**Produce:** el mismo `MetricCardData`; el marcado pasa a
`<strong>Etiqueta</strong>: <span class='bc-metric-value'>valor</span><span class='bc-metric-detail'>insignia — cita</span>`.
El `: ` literal se conserva (lo leen pruebas) y se oculta con `font-size: 0` en la tarjeta y tamaños explícitos en los
hijos.

- [ ] Prueba `test_metric_card_value_and_detail_are_separate`: el HTML de `metric_card_to_html` contiene
  `class='bc-metric-value'>21.5 resp/min<` y la cita dentro de `bc-metric-detail`; sigue cumpliendo
  `_extract_card_border` de `test_visual_consolidation_tanda2.py`.
- [ ] Implementar y correr `tests/test_visual_consolidation_tanda2.py tests/test_hrv_nonlinear.py
  tests/test_rsa_cardiopulmonary.py tests/test_twin_os_phase1.py`.

### Tarea 3: Controles en cuadrícula

**Archivos:** `app/utils/design_system.py` (CSS de `[class*="st-key-bc_lab_controls_"]`).

- [ ] La barra de controles es una cuadrícula `repeat(auto-fit, minmax(240px, 1fr))`; los elementos que deben ir a lo
  ancho (`stRadio`, `stCaption`, `stFileUploader`, `stAlert`, `stTextArea`, `stMarkdown`) ocupan toda la fila con
  `:has()`. Sin `:has()` el navegador los apila como hoy.
- [ ] Medir HRV a 1440 × 900: la barra baja de ~520 px a ≤ 300 px.

### Tarea 4: ECG en dos filas

**Archivos:** `app/utils/ecg_paper.py`, `app/instruments/ecg_trazo.py`, `tests/test_pulido_profesional.py` (solo si
busca la figura por altura).

**Produce:** `strip_figure(signal, fs, *, lead, start_s, duration_s=STRIP_S, filter_label, gain_note=None,
variant=DEFAULT_VARIANT, rows: int = 1)`. Con `rows=2`, la tira de `duration_s` se parte en dos tramos consecutivos de
`duration_s/2` dibujados uno debajo del otro en el mismo papel (separación `ROW_MV`+margen), cada uno con su pulso de
calibración y su rótulo (`II, 0–5 s`, `II, 5–10 s`).

- [ ] Pruebas `test_strip_two_rows_keeps_scale_ratio` (`scaleratio` = 0.4 y ancho del eje = 5.4 s) y
  `test_strip_two_rows_has_two_calibration_pulses` (dos trazas «Calibración 1 mV»), y
  `test_strip_two_rows_doubles_height` (altura ≥ 1.8 × la de una fila de 10 s).
- [ ] Implementar; el Monitoreo usa `rows=2`. La explicación de la compuerta de guardado (el `st.caption` largo de
  `_render_ecg_save_to_twin`) va en un `st.expander("Cómo decide si guarda")` debajo del botón.

### Tarea 5: EEG, Respiración y EMG reordenados

**Archivos:** `app/supermodules/eeg_neuro_lab/page_content.py`, `app/instruments/eeg.py` (`fuente`, `senales`),
`app/supermodules/respiratory_lab/pages.py`, `app/instruments/respiracion.py` (`valores`), `app/main.py`
(`render_emg_page`), `app/instruments/emg.py`.

- [ ] EEG: la procedencia de `fuente()` va en `st.expander("Sobre este registro")`; la página dibuja `senales` a todo el
  ancho y debajo, en dos columnas, `metricas` + `guardar` y las pestañas. Alto por canal 180 px.
- [ ] Respiración: la página dibuja la señal (sin la pestaña «La señal»: queda arriba) y luego `valores`; la
  procedencia en «Sobre este registro»; pestañas «Referencias clínicas» y «Cuestionario» debajo.
- [ ] EMG: con «CSV» y sin archivo, los controles de `fs` y duración no se dibujan hasta que hay archivo, si el código
  los usa solo para leerlo (confirmar con `git grep` antes); si no, se quedan.
- [ ] Correr `tests/test_eeg*.py tests/test_respir*.py tests/test_*emg*.py tests/test_ruta*.py
  tests/test_instruments.py tests/test_fase1_t2_pulido.py`.

### Tarea 6: Variabilidad cardiaca con su señal

**Archivos:** `app/instruments/hrv.py` (nueva `tacograma(ctx, series) -> InstrumentResult`), `app/main.py`
(`render_hrv_page`).

- [ ] Prueba `test_hrv_page_draws_tachogram_before_readings`: en `render_hrv_page`, el primer `plotly_chart` es el
  tacograma (eje y «Intervalo RR (ms)», eje x «Tiempo (s)», n puntos = len(rr_ms)).
- [ ] Implementar: tiempo = suma acumulada de RR; línea con marcadores en `PALETTE.PRIMARY`; alto 280 px. Las tres
  lecturas en tres columnas debajo.

### Tarea 7: Espacios con jerarquía

**Archivos:** `app/supermodules/hubs.py`, `app/utils/design_system.py` (CSS `bc_row_*`).

**Produce:** `render_groups(groups, key, *, feature: bool = False)`; `LAB_THUMBS: Dict[str, Tuple[str, str]]` =
`{"ecg": ("ptb_s0010", "PTB s0010"), "eeg": ("cap_n16", "CAP n16"), "respiratorio": ("drive02_resp", "drive02")}`;
`thumbnail_svg(recording_key: str) -> Optional[str]` (polilínea de 3 s del primer canal, en `PALETTE.TRAZO`, `@st.cache_data`).

- [ ] Prueba `test_lab_thumbnails_only_for_real_recordings`: `thumbnail_svg` da SVG para las tres claves y `None` para
  una inexistente; ninguna fila de EMG ni de Variabilidad cardiaca lleva miniatura.
- [ ] Implementar: «Señales del cuerpo» con `feature=True` (dos columnas, miniatura y su nombre «Registro real: …»);
  los demás grupos en filas compactas de dos columnas. Correr `tests/test_t5_navegacion.py
  tests/test_workspace_foundation.py tests/test_ui_iconos_ruta.py`.

### Tarea 8: Hoy

**Archivos:** `app/supermodules/ui_home.py`, CSS.

- [ ] «Estado por sistema»: sin la insignia «No disponible» repetida (queda el texto); prueba en
  `tests/test_hoy_actividad_alertas.py` que cuenta una sola aparición por fila.
- [ ] Las pastillas de «Explorar por órgano» con el estilo de chip de `bc_quick`.

### Tarea 9: Verificación y entrega

- [ ] `python -m pytest tests/ -q`: 0 fallos.
- [ ] `medir.py` antes y después; capturas «después» a 1440 × 900 y 390 × 844 de las páginas tocadas.
- [ ] Completar §9 del diseño y la entrada del `CHANGELOG.md`; commit a nombre de Luis; push y PR sin unir.

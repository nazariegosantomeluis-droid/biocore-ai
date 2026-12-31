# Identidad v2, fase 3 (laboratorios): plan de implementación

> **Para quien lo ejecute:** se ejecuta tarea por tarea con superpowers:subagent-driven-development (pedido por Luis:
> «Apruebo todo y avanza», 2026-12-25). Pasos con casillas (`- [ ]`).

**Meta:** el lienzo de señal propio de Biocore y los cinco laboratorios (ECG, EEG, EMG, Respiración, Variabilidad
cardiaca) recompuestos con la señal como protagonista, sobre el papel de su sistema, con «medir un tramo».

**Arquitectura:** un componente de Streamlit Components v2 (`st.components.v2.component`, HTML/CSS/JS en línea, sin
archivos ni red) que SOLO dibuja: recibe de Python una especificación ya calculada (puntos reducidos, huecos, papel,
escala, tramo marcado) y devuelve el tramo que la persona arrastra. Toda cifra sale de Python. El tramo también se
elige con un control de Streamlit (accesible con teclado y legible por AppTest); arrastrar en el lienzo y el control
escriben el mismo estado.

**Tecnología:** Streamlit ≥ 1.69 (Components v2 comprobado bajo AppTest el 2026-12-25: el componente se monta y
devuelve su valor por omisión; el JS en línea debe tener un salto de línea en medio, si no Streamlit lo toma por una
ruta), NumPy, pytest + AppTest, Playwright para capturas.

**Diseño (spec):** `docs/evolution/11_IDENTIDAD_V2.md` — §3.2 (regla 3: señal en tinta sobre el papel de su sistema; el
papel ECG conserva 25 mm/s y 10 mm/mV; los demás declaran su escala; regla 4: Integración/HRV en tinta neutra con los
sistemas rotulados), §3.5 (composición del laboratorio), §5.4 (lienzo de señal), §6 fase 3 (aceptación), §8.5
(«Medir un tramo»).

## Restricciones globales

- Ningún cálculo, compuerta, procedencia, texto firmado o legal, ni `url_path` cambia. `git diff origin/main --
  domain/ src/ clinical/ app/supermodules/twin_shell/ app/utils/legal.py docs/legal/` vacío al final.
- «Medir un tramo» solo reutiliza funciones que ya existen, aplicadas al tramo: duración (cálculo directo), número de
  latidos del detector actual y FC media con la misma función que la tira completa (ECG); en los demás, la duración y
  las métricas que su instrumento ya calcula, con sus mismas compuertas (si la función exige un mínimo, el tramo corto
  dice «sin dato» con el motivo). Ningún número nuevo, umbral ni juicio.
- Un hueco en la señal (NaN o muestras perdidas) se dibuja como hueco, nunca se interpola ni se une con una línea.
- El lienzo no inventa datos: la reducción de puntos para dibujar conserva el mínimo y el máximo de cada columna de
  píxeles (no se pierde un pico R).
- Colores solo de `PALETTE`/`SYSTEMS`; el color de un sistema siempre va con su nombre escrito.
- El lienzo lleva `role="img"` y un `aria-label` con lo que muestra (canal, duración, escala, tramo); el tramo se puede
  elegir sin ratón.
- Plotly sigue en los espectros, la dispersión, las 12 derivaciones y lo que no sea una señal en el tiempo.
- Sin dependencias nuevas ni librerías de JS externas.
- Commits a nombre de Luis Nazariego Santome, sin atribución a Claude. UI y comentarios en español; archivos nuevos en
  LF; los CRLF se conservan.

## Foco de revisión

1. Una señal con NaN al principio, en medio y al final se dibuja con sus huecos y el tramo que los cruza dice cuántas
   muestras faltan, sin rellenarlas.
2. Un tramo más corto que lo que pide una función (pocas respiraciones, pocos latidos, pocos RR) dice «sin dato» con el
   motivo de esa función, no un número.
3. Arrastrar en el lienzo y mover el control del tramo dan el mismo tramo y la misma medida.
4. El ECG en el lienzo conserva su escala: 0.04 s y 0.1 mV ocupan los mismos píxeles, pulso de calibración de 1 mV,
   rótulo «25 mm/s · 10 mm/mV · muestras/s · filtro».
5. A 390 px ningún laboratorio se desplaza de lado y la señal aparece antes de 1.5 pantallas.

---

### Task 1: Lienzo de señal

**Archivos:** crear `app/shell/signal_canvas.py` (especificación pura + componente); prueba `tests/test_signal_canvas.py`.

**Interfaces:**
- Produce: `CanvasChannel` (frozen dataclass: `name: str`, `values: np.ndarray`, `fs: float`, `unit: str`,
  `t0: float = 0.0`); `CanvasScale` (frozen: `mm_per_s: Optional[float]`, `mm_per_unit: Optional[float]`,
  `label: str`); `canvas_spec(channels: Sequence[CanvasChannel], *, system: str, scale: CanvasScale, caption: str,
  width_px: int = 1100, tramo: Optional[Tuple[float, float]] = None) -> dict` (pura: por canal, columnas de píxel con
  `[min, max]` o `None` donde hay hueco; colores del papel de `SYSTEMS[system]` y la tinta; rótulo del sistema; escala;
  `aria_label`); `render_signal_canvas(spec: dict, *, key: str) -> Optional[Tuple[float, float]]` (monta el
  componente y devuelve el tramo arrastrado o `None`).
- Con `mm_per_s` y `mm_per_unit` (ECG), los píxeles por milímetro son los mismos en los dos ejes y la cuadrícula de 1 y
  5 mm cae en milímetros reales; sin ellos, la cuadrícula es la del papel del sistema sin unidades y la escala se
  declara en el rótulo.

- [ ] Pruebas: `test_envolvente_conserva_picos` (un pico de una muestra sobrevive a la reducción),
  `test_huecos_no_se_unen` (NaN al inicio, en medio y al final → columnas `None` y cuenta de muestras faltantes),
  `test_ecg_mismos_pixeles_por_mm`, `test_colores_del_sistema_con_su_nombre`, `test_aria_label_dice_canal_duracion_escala`,
  `test_se_monta_dos_veces_en_una_pagina` (AppTest, dos claves). Ver que fallan.
- [ ] Implementar `canvas_spec` y el componente (SVG dibujado por el JS a partir de la especificación; arrastre →
  `setStateValue("tramo", [t0, t1])`; sin red).
- [ ] `python -m pytest tests/test_signal_canvas.py -q`: pasan. Suite completa: 0 fallos. Commit.

### Task 2: Medir un tramo

**Archivos:** crear `app/shell/tramo.py`; prueba `tests/test_tramo.py`.

**Interfaces:**
- Consume: `render_signal_canvas` (tarea 1).
- Produce: `tramo_control(duration_s: float, *, key: str, canvas_tramo: Optional[Tuple[float, float]]) ->
  Tuple[float, float]` (control de rango de Streamlit; si llega un tramo del lienzo, lo adopta); `TramoRow` (frozen:
  `label: str`, `value: Optional[str]`, `unit: str`, `badge: str`, `reason: Optional[str]`);
  `render_tramo(rows: Sequence[TramoRow], *, key: str) -> None` (fila de lecturas con su sello; `value None` → «Sin
  dato: <motivo>»); `segment(values: np.ndarray, fs: float, tramo, t0: float = 0.0) -> Tuple[np.ndarray, int]` (el
  trozo y cuántas muestras faltan en él).

- [ ] Pruebas: `test_el_lienzo_y_el_control_dan_el_mismo_tramo`, `test_tramo_fuera_de_rango_se_recorta_y_se_dice`,
  `test_segmento_cuenta_huecos`, `test_fila_sin_dato_dice_el_motivo`. Ver que fallan.
- [ ] Implementar. Suite completa: 0 fallos. Commit.

### Task 3: ECG en el lienzo

**Archivos:** `app/utils/ecg_paper.py` (`strip_canvas_spec`, con las mismas constantes de escala que `strip_figure`),
`app/instruments/ecg_trazo.py` (Monitoreo dibuja con el lienzo; las 12 derivaciones siguen en Plotly), pruebas
`tests/test_pulido_profesional.py` (las comprobaciones del papel pasan a la especificación del lienzo: mismas
propiedades) y `tests/test_ecg_lienzo.py`.

- [ ] Pruebas: escala (foco 4), pulso de calibración, rótulo con muestras/s y filtro, papel de Corazón;
  `test_tramo_ecg` (duración; latidos del detector actual dentro del tramo; FC media con la misma función que la
  tira; tramo con pocos latidos → «sin dato» con el motivo del detector). Ver que fallan.
- [ ] Implementar; el desplazador de la tira de 10 s y el tramo conviven (el tramo se mide dentro de la tira que se
  ve). Suite completa: 0 fallos. Capturas de ECG a 1440 y 390. Commit.

### Task 4: EEG en el lienzo

**Archivos:** `app/instruments/eeg.py` (`senales` dibuja los canales apilados en el lienzo con el papel de Cerebro y
su escala en µV declarada), prueba `tests/test_eeg_lienzo.py`.

- [ ] Pruebas: canales apilados con su nombre, escala declarada, papel de Cerebro; `test_tramo_eeg` (duración y, si
  la función de bandas del instrumento acepta un trozo, sus potencias sobre el tramo con su misma compuerta; si no,
  solo la duración). Ver que fallan.
- [ ] Implementar. Suite completa: 0 fallos. Capturas de EEG a 1440 y 390. Commit.

### Task 5: EMG y Respiración en el lienzo

**Archivos:** `app/instruments/emg.py` (`trazo`, papel de Músculo), `app/instruments/respiracion.py` (`senales`, papel
de Respiración; el inicio de cada respiración contada se marca sobre la señal), pruebas `tests/test_emg_lienzo.py`,
`tests/test_respiracion_lienzo.py`.

- [ ] Pruebas: papel y escala de cada uno; `test_tramo_emg` (duración y las métricas que el análisis del EMG ya
  calcula, aplicadas al tramo); `test_tramo_respiracion` (duración y la FR de Count-orig sobre el tramo; con menos de
  3 respiraciones, «sin dato» con ese motivo). Ver que fallan.
- [ ] Implementar; arreglar los títulos de gráficas recortados de Respiración a 390 px. Suite completa: 0 fallos.
  Capturas a 1440 y 390. Commit.

### Task 6: Variabilidad cardiaca en el lienzo

**Archivos:** `app/instruments/hrv.py` (`tacograma` en el lienzo: tiempo contra RR en ms, tinta neutra con «Corazón»
rotulado, regla 4), prueba `tests/test_hrv_lienzo.py`.

- [ ] Pruebas: el tacograma como canal del lienzo con su escala en ms; `test_tramo_hrv` (duración y las métricas del
  dominio del tiempo que el instrumento ya calcula, con su mismo mínimo de intervalos; por debajo, «sin dato»). Ver
  que fallan.
- [ ] Implementar. Suite completa: 0 fallos. Capturas a 1440 y 390. Commit.

### Task 7: Composición de los cinco laboratorios

**Archivos:** las páginas de los cinco laboratorios (`app/main.py` y los módulos que las componen),
`app/utils/design_system.py` (CSS por `.st-key-*`), prueba `tests/test_laboratorios_composicion.py` y un script de
medición `tools/medir_primera_pantalla.py` (Playwright; no lo corre la suite).

- [ ] Pruebas: en cada laboratorio, el orden es título con su sistema («Corazón · …», el color con la palabra), la
  señal, la fila de lecturas y después lo plegado; la fuente se elige con un control segmentado nativo donde hoy es
  un `st.radio` estilado (mismas opciones, misma clave). Ver que fallan.
- [ ] Implementar; corregir el hueco y el rótulo recortado del papel ECG y el desplazamiento lateral a 390 px que
  toquen a los laboratorios. Medir con el script: la señal empieza dentro de la primera pantalla a 1440 × 900 y antes
  de 1.5 pantallas a 390 × 844 en los cinco. Suite completa: 0 fallos. Commit.

### Task 8: Verificación y entrega

- [ ] `python -m pytest tests/ -q`: 0 fallos; el diff de rutas protegidas, vacío.
- [ ] Capturas de los cinco laboratorios a 1440 × 900 y 390 × 844 y una hoja de contacto; revisar en ellas los cinco
  puntos del foco de revisión.
- [ ] CHANGELOG (fase 3, con cada prueba movida y por qué) y CLAUDE.md (el lienzo, «medir un tramo», la composición
  de los laboratorios). Commit. El push y el PR los hace el coordinador tras la revisión final.

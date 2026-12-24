# Identidad v2, fases 1 y 2 (kit y marco): plan de implementación

> **Para quien lo ejecute:** se ejecuta tarea por tarea con superpowers:subagent-driven-development (pedido por Luis).
> Pasos con casillas (`- [ ]`).

**Meta:** el kit de marca v2 en el repositorio y la app entera vestida con él: colores, letra, logo, menú con los
cuatro sistemas, sellos de procedencia nuevos, en Streamlit ≥ 1.69, sin cambiar cálculos ni textos.

**Arquitectura:** el kit v2 vive en `docs/marca/Biocore-Kit-de-marca-v2/` y su `biocore-tokens.json` es la fuente de
verdad; `PALETTE` (nombres conservados) y `.streamlit/config.toml` copian sus valores y las pruebas los comparan. El
menú pasa a ser propio (`st.navigation(position="hidden")` + `st.page_link`), para poder poner los sistemas bajo
Laboratorios.

**Tecnología:** Streamlit ≥ 1.69, Python 3.13, pytest + AppTest, fontTools (recorte y logo en trazos), npm (solo para
descargar las fuentes de Fontsource), Playwright (capturas).

**Diseño:** `docs/evolution/11_IDENTIDAD_V2.md` (§3 identidad, §5 técnica, §8 decisiones, §9 respuestas de Luis).

## Restricciones globales

- Valores exactos del §3.2 y §8.2 del diseño (tinta `#1C2230`, tinta 2 `#555C6B`, bordes `#D5D8DE`/`#E6E8EC`, naranja
  de marca `#E8590C` solo en el logo, la tabla de los cuatro sistemas, estados `#1F6B4A`/`#9A5B00`/`#A3182E`).
- Letra: Schibsted Grotesk (títulos), Atkinson Hyperlegible Next (texto), Atkinson Hyperlegible Mono (cifras); Archivo
  ancho 75 peso 800 solo para el logotipo, convertido a trazos.
- Ningún cálculo, compuerta, procedencia, texto firmado o legal, ni `url_path` cambia. `git diff origin/main --
  domain/ src/ clinical/ app/supermodules/twin_shell/ app/utils/legal.py docs/legal/` vacío al final.
- Las palabras de procedencia no cambian; solo la forma del sello (§8.1 del diseño).
- Ninguna prueba se relaja: una prueba que codifica el kit v1.1 pasa a comparar contra el kit v2 (cambio de fuente de
  verdad aprobado por Luis el 2026-12-24) y se anota en el CHANGELOG.
- Sin OmniCore en la app (`st.logo` lleva Biocore). Commits a nombre de Luis Nazariego Santome, sin atribución a Claude.
- UI y comentarios en español. Archivos nuevos en LF.

## Foco de revisión

1. Una página oculta (las 36 siguen registradas) abierta por su dirección debe seguir funcionando con el menú propio, y
   el menú debe marcar el espacio al que pertenece.
2. Un valor `ARRASTRE_TEMPORAL` debe seguir diciendo su edad y su procedencia de origen con el sello nuevo.
3. A 390 px el menú propio debe abrirse y cerrarse como el de hoy (empieza cerrado en el celular).
4. Un glifo español (á é í ó ú ñ ü ¿ ¡ « » ° µ ₂ ·) que falte en las fuentes recortadas se ve con la letra de respaldo.
5. Con Streamlit 1.69 algún selector `data-testid` del CSS puede no aplicar ya: debe notarse en las capturas.

---

### Tarea 1: Kit de marca v2

**Archivos:**
- Crear: `docs/marca/Biocore-Kit-de-marca-v2/` con `LEEME.md` (manual breve: logo y usos, color, sistemas, sellos,
  letra, reglas del §3), `01-Logos/` (`biocore-logo.svg`, `biocore-logo-sobre-tinta.svg`, `biocore-logo-mono.svg`,
  `biocore-isotipo.svg`), `02-Tipografias/` (los `.woff2` variables y sus `OFL.txt`), `03-Color/biocore-tokens.json`,
  `04-Elementos-graficos/` (íconos y sellos del v1.1 con `#0891b2` → `#1C2230`).
- Crear: `tools/build_kit_v2.py` (descarga con `npm pack` las fuentes de `@fontsource-variable/schibsted-grotesk`,
  `@fontsource-variable/atkinson-hyperlegible-next`, `@fontsource-variable/atkinson-hyperlegible-mono` y
  `@fontsource-variable/archivo`; dibuja el logotipo en trazos con fontTools en `wdth=75, wght=800`; recolorea los SVG).
- Modificar: `THIRD_PARTY_NOTICES.md` (cada fuente con la licencia que traiga su paquete, leída del archivo).
- Prueba: `tests/test_kit_v2.py`

**Interfaces:**
- Produce: `docs/marca/Biocore-Kit-de-marca-v2/03-Color/biocore-tokens.json` con
  `{"version": "2.0", "color": {"tinta": …, "tinta-2": …, "borde": …, "borde-suave": …, "fondo": "#FFFFFF",
  "marca-naranja": "#E8590C", "estado-estable": …, "estado-alerta": …, "estado-critico": …},
  "sistemas": {"corazon": {"nombre": "Corazón", "fuerte", "texto", "cuadricula-5mm", "cuadricula-1mm", "papel"}, …},
  "tipografia": {"titulos": "Schibsted Grotesk", "texto": "Atkinson Hyperlegible Next", "cifras": "Atkinson
  Hyperlegible Mono"}, "espaciado"/"radio"/"estilos": los del v1.1 copiados}`.

- [ ] Pruebas en `tests/test_kit_v2.py`, que fallan sin el kit:
  `test_tokens_v2_son_los_del_diseno` (cada valor del §3.2 y §8.2, exacto),
  `test_textos_pasan_wcag` (tinta, tinta-2, cada `texto` de sistema y los tres estados ≥ 4.5:1 sobre `#FFFFFF` y
  sobre el `papel` de su sistema; reutiliza `contrast_ratio` de `tests/test_fase1_t1_diseno.py` o de `design_system`),
  `test_naranja_no_es_color_de_texto` (< 4.5:1 y solo aparece en `01-Logos/`),
  `test_logo_tiene_la_geometria_del_banco` (`viewBox="0 0 40 24"` en el isotipo, el `rect` y el `path`
  `M5 14 H12 L15 6 L18 19 L21 10 H35` del §8.3),
  `test_logotipo_en_trazos` (los SVG del logo no tienen `<text>` ni piden fuentes),
  `test_fuentes_cubren_el_espanol` (cada `.woff2` de texto y cifras trae los glifos de «áéíóúÁÉÍÓÚñÑüÜ¿¡«»°µ₂·–—»),
  `test_elementos_sin_el_teal_v11` (ningún SVG de `04-Elementos-graficos/` contiene `#0891b2`, sin importar mayúsculas),
  `test_licencias_anotadas` (cada familia aparece en `THIRD_PARTY_NOTICES.md` y su `OFL.txt` existe).
- [ ] Correr `python -m pytest tests/test_kit_v2.py -q` y ver que fallan.
- [ ] Escribir `tools/build_kit_v2.py`, correrlo y escribir `LEEME.md`.
- [ ] Correr las pruebas: pasan.
- [ ] Commit: «Identidad v2, tarea 1: kit de marca v2».

### Tarea 2: Streamlit 1.69

**Archivos:** `requirements.txt` (piso `streamlit>=1.69.0`), lo que se rompa.

- [ ] Instalar 1.69 en el entorno de pruebas y correr `python -m pytest tests/ -q -x --ff`; anotar cada fallo.
- [ ] Arreglar cada fallo en su causa (systematic-debugging); ninguna prueba se relaja.
- [ ] Suite completa: 0 fallos. Commit: «Identidad v2, tarea 2: Streamlit 1.69».

### Tarea 3: Tema v2

**Archivos:** `app/utils/design_system.py` (`PALETTE`, `CONTRAST_PAIRS`, `FONT_TITLE`, `FONT_TEXT`, nuevo
`FONT_NUMBERS`, nuevo `SYSTEMS`, tokens `ECG_*` = papel de Corazón, `TYPE` con las familias nuevas),
`.streamlit/config.toml`, `app/static/marca/` (fuentes y elementos del kit v2), `tools/subset_fonts.py` (las familias
nuevas), pruebas `tests/test_tema_papel.py` → `tests/test_tema_v2.py`, `tests/test_tokens_marca_v11.py` →
`tests/test_tokens_marca_v2.py`, `tests/test_fase1_t1_diseno.py`, `tests/test_fuentes_subconjunto.py`.

**Interfaces:**
- Consume: el JSON de la tarea 1.
- Produce: `SYSTEMS: Dict[str, SystemColors]` en `design_system.py`, claves `"corazon"`, `"respiracion"`, `"cerebro"`,
  `"musculo"`; `SystemColors` (frozen dataclass) con `name: str`, `strong`, `text`, `grid_major`, `grid_minor`,
  `paper: str`, `pages: Tuple[str, ...]` = `("ecg", "hrv")`, `("respiratorio",)`, `("eeg",)`, `("emg",)`.
  `SYSTEM_OF_PAGE: Dict[str, str]` (url_path → clave). `PALETTE.PRIMARY` = tinta, `PALETTE.TRAZO` = tinta,
  `PALETTE.STABLE/WARNING/CRITICAL` = §8.2.

- [ ] Reescribir las pruebas del tema para que comparen con el kit v2 (mismas comprobaciones que hoy: cada color es su
  token, config.toml = PALETTE, pares WCAG, fuentes servidas, recursos existen, sin sombras ni mayúsculas) y agregar
  `test_systems_son_los_del_kit` y `test_ninguna_pagina_pide_el_teal_v11` (ningún archivo de `app/` contiene
  `#0e7490`, `#0891b2` ni pide un recurso `-papel.svg` del v1.1). Ver que fallan.
- [ ] Cambiar `PALETTE`, `SYSTEMS`, `config.toml` (con `[[theme.fontFaces]]` de las tres familias) y copiar los
  recursos; correr el recorte de fuentes.
- [ ] `python -m pytest tests/ -q -k "tema or tokens or diseno or fuentes or contraste"`: pasan. Suite completa: 0
  fallos. Commit.

### Tarea 4: Logo y menú propio con los cuatro sistemas

**Archivos:** crear `app/shell/menu.py`; modificar `app/main.py` (`st.navigation(..., position="hidden")`, `st.logo`
con `biocore-logo.svg` e isotipo), `app/shell/spaces.py` (si hace falta la tabla del menú),
`app/utils/design_system.py` (CSS del menú con `.st-key-bc_menu`), `app/supermodules/ui_home.py` (logo de Hoy), pruebas
`tests/test_t5_navegacion.py`, `tests/test_navegacion_cierre_fase1.py`, `tests/test_ui_iconos_ruta.py`, nueva
`tests/test_menu_sistemas.py`.

**Interfaces:**
- Consume: `SYSTEMS`, `SYSTEM_OF_PAGE` (tarea 3).
- Produce: `MenuItem` (frozen dataclass: `url_path: str`, `label: str`, `level: int` 0 o 1, `system: Optional[str]`),
  `MENU: Tuple[MenuItem, ...]` = los siete espacios en su orden y, justo después de Laboratorios, nivel 1:
  Corazón → `ecg`, Respiración → `respiratorio`, Cerebro → `eeg`, Músculo → `emg`;
  `render_menu(current_url: str) -> None` (dibuja en el menú lateral, dentro de `st.container(key="bc_menu")`, con
  `st.page_link`; marca el espacio de `current_url` vía `DESTINATION_OF` y, si es de un sistema, también su entrada).

- [ ] Pruebas en `tests/test_menu_sistemas.py`: `test_menu_tiene_siete_espacios_y_cuatro_sistemas` (labels y orden
  exactos), `test_cada_entrada_abre_una_pagina_registrada` (ningún `url_path` nuevo), `test_pagina_oculta_marca_su_espacio`
  (abrir `hrv` marca Laboratorios y Corazón; abrir `bibliografia` marca Biblioteca), `test_sin_omnicore` (ningún
  archivo de `app/` pide `omnicore`), `test_menu_sin_controles_de_laboratorio` (lo de `test_navegacion_cierre_fase1`).
  Ver que fallan.
- [ ] Implementar. Las pruebas de navegación que leen el menú de `st.navigation` pasan a leer los `page_link` de
  `bc_menu` (misma comprobación: siete espacios visibles, las 36 páginas registradas, las retiradas no enlazadas).
- [ ] Suite completa: 0 fallos. Capturas del menú a 1440 y 390 px. Commit.

### Tarea 5: Sellos de procedencia v2

**Archivos:** `app/utils/design_system.py` (`badge_html`, `BADGES`), `app/supermodules/ui_home.py` (`seal_html`,
`PROVENANCE_SEAL`), `app/shell/context_bar.py` (si dibuja sellos), CSS; prueba nueva `tests/test_sellos_v2.py`.

**Interfaces:**
- Produce: `SEAL_FORM: Dict[str, str]` en `design_system.py`, palabra → forma (`"continuo"`, `"gris"`,
  `"discontinuo"`, `"punteado"`), según el §8.1 del diseño; `seal_html(word: str, citation: Optional[str] = None,
  age: Optional[str] = None) -> str` como único dibujo de sello (HTML con la palabra en texto real, clase
  `bc-seal bc-seal--<forma>`), usado por `badge_html` y por `ui_home.seal_html`.

- [ ] Pruebas: `test_cada_palabra_de_hoy_tiene_forma` (todas las de `BADGES` y `PROVENANCE_SEAL`, ninguna sin forma),
  `test_validado_lleva_su_cita_corta` (`[RCP2017]` → «RCP 2017»), `test_arrastre_conserva_edad_y_origen`,
  `test_sin_dato_no_lleva_sello`, `test_sello_es_texto_real` (la palabra está en el HTML, sin `<img>`). Ver que fallan.
- [ ] Implementar con CSS (`border-style` solid/dashed/dotted, colores tinta y tinta 2); los SVG de sellos del v1.1 dejan
  de usarse en la app.
- [ ] Suite completa: 0 fallos (las pruebas que buscaban `<img …sello…>` buscan el sello de texto: anotar). Commit.

### Tarea 6: CSS frágil acotado

**Archivos:** `app/utils/design_system.py`; prueba `tests/test_css_fragil.py`.

- [ ] Prueba `test_selectores_data_testid_acotados`: todos los `[data-testid=…]` del CSS global salen de una sola
  función `_streamlit_internals_css()`, y su número no pasa del que haya tras la tarea 5 (anotado en la prueba).
  Ver que falla.
- [ ] Mover esos selectores a `_streamlit_internals_css()` y sustituir por `.st-key-*` o tema nativo los que se puedan
  sin cambiar widgets.
- [ ] Suite completa: 0 fallos. Commit.

### Tarea 7: Verificación y entrega

- [ ] `python -m pytest tests/ -q`: 0 fallos; `git diff origin/main --stat -- domain/ src/ clinical/
  app/supermodules/twin_shell/ app/utils/legal.py docs/legal/` vacío.
- [ ] Capturas de las siete portadas y de ECG, EEG, HRV y Respiración a 1440 × 900 y 390 × 844; revisar en ellas el
  foco de revisión 3, 4 y 5.
- [ ] CHANGELOG (entrada de la identidad v2, fases 1 y 2) y CLAUDE.md (el kit v2 es la fuente de verdad visual; el
  menú propio; los sellos v2; Streamlit ≥ 1.69).
- [ ] Commit, push de `evolucion/identidad-v2` y PR sin unir.

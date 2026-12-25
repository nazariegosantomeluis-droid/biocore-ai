# 11 · Identidad v2: papel por sistema (diseño, 2026-12-24)

Pedido de Luis (2026-12-24): «necesito un rediseño total de la plataforma para que no solo sea innovadora, sino que
también se vea innovadora; busca bien en todas las webs cómo debes diseñar toda la plataforma». Decisiones suyas del
mismo día:

- **Marca:** «Identidad nueva». El kit v1.1 deja de ser la fuente de verdad visual cuando esta identidad se apruebe;
  sus reglas de honestidad se conservan.
- **Técnica:** «Decide tú tras investigar». Decidido abajo (§5).
- **Dirección:** «la opción de Mezcla A+B, pero con el logo de la opción C; los logos de las otras dos me parecen algo
  genéricos».

Investigación con fuentes: `reports/Rediseño visual de Biocore.md` (fuera del repositorio; resumen en §2). Maquetas: el
lienzo «Biocore: direcciones de rediseño» (artefacto de claude.ai), artboard «Elegida».

## 1. Para qué

Que Biocore se reconozca a primera vista como lo que es: un laboratorio de fisiología con señales reales que dice de
dónde sale cada número. Que se vea innovador por eso, no por efectos.

## 2. Lo que dice la investigación (resumen)

- Ningún competidor de educación médica revisado (Labster, Visible Body, Complete Anatomy, PhET, AMBOSS, Brilliant)
  muestra la procedencia de cada valor: es el hueco que ocupa Biocore.
- Los líderes despejan el lienzo: la simulación o la señal es el área principal, pocos controles con rótulos de 1 a 3
  palabras, ayuda a demanda (guía de PhET; Labster quitó su Labpad en 2024 «for more visibility in the lab»).
- En 2025–2026 lo que se lee como genérico: gradientes morados, todo en tarjetas con borde, emoji en el menú, insignias
  que fingen estar «en vivo», y el cliché de segundo orden (fondo crema, títulos con serifa, terracota). Apple y Google
  limitan sus efectos (Liquid Glass, M3 Expressive) a los controles, nunca al contenido.
- Aprendizaje: predecir antes de ver, segmentar, rótulos sobre el trazo, práctica de recuperación y guía que se pueda
  retirar ayudan. Rachas, insignias y tablas de posiciones tienen efectos pequeños y a veces dañinos. La inmersión
  (realidad virtual) subió la presencia y bajó el aprendizaje.
- Streamlit 1.69.0 (21 de diciembre de 2026) trae tema completo (`oklch`, fuentes, radios, colores de gráfica),
  `st.card`, `st.grid`, `size` en controles, `st.bottom`, cajones laterales y Components v2 sin iframe. La guía oficial
  pide no apuntar CSS a `data-testid` (hoy `design_system.py` tiene 79 selectores así).

## 3. La identidad: «papel por sistema»

Base de la opción A (papel milimétrico), color por sistema de la opción B, logo de la opción C.

### 3.1 Logo

- **Isotipo:** un rectángulo redondeado en tinta con un trazo de señal en naranja dentro (opción C, sin cambios de
  forma). **Logotipo:** «BIOCORE» en Archivo condensada (ancho 75), peso 800.
- El naranja `#E8590C` es solo de la marca: logo, ícono de la app y piezas de marca. No es color de interfaz ni de
  estado, y nunca va como texto (3.6:1 sobre blanco).
- Versiones: sobre blanco (la de la maqueta), sobre tinta (rectángulo en blanco o contorno), monocromo, y el isotipo
  solo para favicon e ícono de la app.

### 3.2 Color

| Papel | Valor | Uso |
|---|---|---|
| Fondo | `#FFFFFF` | página |
| Tinta | `#1C2230` | texto, trazos de señal, botón principal |
| Tinta 2 | `#555C6B` | texto secundario (6.6:1 sobre blanco) |
| Borde | `#D5D8DE` / `#E6E8EC` | controles / separadores |
| Naranja de marca | `#E8590C` | solo el logo |

Cada sistema del cuerpo tiene su color, y su papel es la cuadrícula de 1 y 5 mm teñida con él:

| Sistema | Fuerte (gráficos) | Texto (≥ 4.5:1) | Cuadrícula 5 mm | Cuadrícula 1 mm | Papel |
|---|---|---|---|---|---|
| Corazón | `#B3203A` | `#8E1A2F` | `#E9AFAF` | `#F6DADA` | `#FFFAFA` |
| Respiración | `#1D64A6` | `#154C80` | `#A9C8E6` | `#DCE9F5` | `#F7FAFE` |
| Cerebro | `#5B3FAF` | `#46308A` | `#C4B6E6` | `#E7E0F5` | `#FAF8FE` |
| Músculo | `#23704F` | `#1A573D` | `#A8D2BD` | `#DCEFE5` | `#F7FCF9` |

Reglas:

1. El color de un sistema **siempre** va con su nombre («Corazón · Laboratorio»), nunca solo.
2. El color de sistema orienta (dónde estoy); **no** dice procedencia ni estado clínico.
3. La señal se dibuja en tinta sobre el papel de su sistema; el papel ECG conserva su escala fija (25 mm/s,
   10 mm/mV) y los demás laboratorios declaran la suya.
4. Integración (HRV, varias señales) usa tinta neutra y los colores de los sistemas que mezcla, cada uno rotulado.
5. Sin sombras proyectadas, sin vidrio sobre contenido, sin gradientes decorativos.

### 3.3 Procedencia como sello

Los sellos son la firma visual de Biocore. Corrección respecto a la maqueta: el sello **no** usa el color del sistema
(ahí «Simulación» salió en carmín); usa tinta y se distingue por forma y palabra:

| Procedencia en pantalla | Sello |
|---|---|
| Validado por fuente | contorno de tinta continuo + la cita corta («RCP 2017») |
| Cálculo directo | contorno gris continuo |
| Simulación | contorno de tinta discontinuo, y la palabra escrita también sobre el trazo |
| Sin dato | sin sello: «Sin dato:» y el motivo en texto |

Los estados clínicos (puntos NEWS2) siguen diciéndose en número y palabra; no se usan rojos de alarma ni parpadeo.

### 3.4 Letra

- Títulos: **Schibsted Grotesk** 600–700.
- Texto: **Atkinson Hyperlegible Next** 400–600 (diseñada para lectura con baja visión).
- Cifras y escalas: **Atkinson Hyperlegible Mono** (cifras de ancho fijo para valores que cambian).
- Archivo condensada: solo el logotipo (se entrega como SVG; la app no carga la fuente).
- Las fuentes se sirven desde `app/static/` (como hoy) y se recortan al español. Licencias por confirmar al descargarlas
  (todas se publican en Google Fonts; se anotan en `THIRD_PARTY_NOTICES.md` con su licencia real).

### 3.5 Composición

- Menú lateral con los siete espacios; Laboratorios se abre en sus cuatro sistemas con su cuadrito de color.
- Una línea de estado arriba (paciente, fuente, IA).
- Laboratorio: título con el sistema, fuente en un control segmentado, la señal a todo el ancho, la fila de lecturas
  (rótulo, cifra grande, unidad, sello) y las acciones; lo demás plegado o en un cajón lateral.
- Los mosaicos idénticos desaparecen: listas con jerarquía y, donde hay registro real, su miniatura en el papel de su
  sistema.

## 4. Metas, no metas y antimetas

- **Metas:** la identidad aplicada a los siete espacios y a las 36 páginas (al menos su marco); la señal como
  protagonista en cada laboratorio; procedencia visible en cada valor; WCAG 2.2 AA; funciona a 390 px.
- **No metas:** contenido médico nuevo; cambios de cálculos, compuertas, procedencia o `url_path`; tocar `twin_shell/`
  (sus páginas heredan el tema y nada más, salvo autorización de su responsable); cambiar textos legales firmados
  (el «BIOCORE AI» del aviso y del pie sigue hasta la decisión K8); cuentas, progreso entre sesiones, rachas, insignias.
- **Antimetas** (fallaría aunque funcione): que se vea como plantilla de SaaS; cualquier indicador falso de «en vivo»;
  un color sin palabra; el aspecto oscuro de monitor de UCI; animaciones que distraigan del trazo.

## 5. Técnica decidida

1. **Streamlit ≥ 1.69** en `requirements.txt`, el `.venv` y Streamlit Cloud (hoy 1.66.1–1.67).
2. **Tema nativo primero:** colores, fuentes, radios y colores de gráfica en `.streamlit/config.toml`; `PALETTE` y los
   tokens de `design_system.py` pasan a la identidad v2 y se comparan con un `biocore-tokens.json` nuevo del kit v2.
3. **Menos CSS frágil:** se sustituyen por API nativa los controles segmentados (`st.segmented_control`), mosaicos
   (`st.container`/`st.card`), apilado (`st.grid`), la franja de la Ruta (`st.bottom`) y separadores (`st.space`,
   `divider`). Lo que quede de CSS va en `.st-key-*`; `data-testid` solo en un archivo aislado y contado por una prueba.
4. **Cuatro componentes propios (Components v2)**, con la lógica en Python y el JS solo para dibujar:
   1. **Lienzo de señal** (primero): papel por sistema, escala, bandas apiladas, huecos honestos, selección de un tramo
      que Python mide.
   2. Camino de la Ruta.
   3. Fichas de cita del tutor.
   4. Cuerpo del paciente (solo si el responsable de `twin_shell/` lo autoriza).
   Las pruebas de AppTest siguen leyendo los valores, que salen de Python; el dibujo se revisa con capturas.
5. Plotly sigue en las gráficas que no son el lienzo (espectros, dispersión).

## 6. Fases

| Fase | Entrega | Aceptación |
|---|---|---|
| 1 · Kit v2 | `docs/marca/Biocore-Kit-de-marca-v2/` (logo en SVG en sus versiones, tokens en JSON, fuentes recortadas, manual breve en Markdown) | tokens que pasan WCAG medidos por prueba; logo en 4 versiones |
| 2 · Marco | Streamlit 1.69, tema v2, menú con sistemas, línea de estado, sellos, CSS frágil reducido | suite completa en verde; ninguna página muestra el teal del kit v1.1; capturas de las 7 portadas |
| 3 · Laboratorios | lienzo de señal v2 y los 5 laboratorios recompuestos | la señal en la primera pantalla a 1440 × 900 y antes de 1.5 pantallas a 390 px |
| 4 · Espacios | Hoy, Paciente, Ruta (camino), Biblioteca, Pregunta (fichas de cita), Ajustes | capturas aprobadas por Luis |
| 5 · Cierre | celular, accesibilidad (teclado, lector), CHANGELOG y CLAUDE.md | WCAG 2.2 AA en las 7 portadas; suite en verde |

Cada fase en su rama, con su PR a nombre de Luis; unirla es decisión suya.

## 7. Lo que queda al constructor

Nombres de archivos y funciones, el recorte de fuentes, el orden interno de cada fase, y cómo partir el CSS restante,
siempre dentro de las reglas de arriba y de CLAUDE.md.

## 8. Decisiones del diseñador tras la revisión del constructor (2026-12-24)

Marcadas como decisión del diseñador (no de Luis); se pueden corregir.

1. **Procedencia (amplía §3.3).** Se conservan TODAS las palabras de hoy, sin juntar ninguna: las de `Provenance` que
   muestra `ui_home.PROVENANCE_SEAL` (Medido, Simulado, Calculado por modelo, Referencia citada, Arrastre temporal con
   su edad) y las de `BADGES` (Validado por fuente, Cálculo directo, Simulación, Criterio BIOCORE, sin dato). La tabla
   del §3.3 son las cuatro FORMAS del sello, no cuatro palabras:
   - contorno de tinta continuo: Medido, Validado por fuente, Referencia citada, Criterio BIOCORE (firmado); si hay cita
     corta, va dentro (sale de la clave de cita que ya trae el valor: `[RCP2017]` → «RCP 2017»; sin clave, sin cita);
   - contorno gris continuo: Cálculo directo, Calculado por modelo, derivados y FC acoplada (con su regla);
   - contorno discontinuo: Simulación / Simulado;
   - contorno punteado con la edad: Arrastre temporal («Simulado · hace 3 min» conserva su palabra de origen);
   - sin sello: sin dato, con su motivo.
   Un registro real de PhysioNet conserva lo que dice hoy (su nombre y licencia; no escribe al gemelo).
2. **Estados clínicos.** `STABLE`, `WARNING`, `CRITICAL` siguen existiendo (los usan `twin_shell/` y los avisos) con
   valores nuevos de la paleta v2, distintos en luminosidad y no solo en tono, siempre con su palabra y sin parpadeo:
   estable `#1F6B4A`, atención `#9A5B00`, crítico `#A3182E` (todos ≥ 4.5:1 sobre blanco; se miden en `CONTRAST_PAIRS`).
   `twin_shell/` hereda los valores sin que se toque su código.

   **Ajuste del diseñador (2026-12-24), por contraste de objetos gráficos y contornos de control (WCAG 1.4.11, 3:1):**
   el borde #D5D8DE daba 1.43:1 y las cuadrículas de 5 mm, menos de 2:1 sobre su papel. (a) Nuevo token `borde-control`
   #868C98 (3.38:1 sobre blanco) para el contorno de campos y botones; #D5D8DE y #E6E8EC quedan para separadores y
   adornos. (b) La cuadrícula de 5 mm de cada sistema es su fuerte mezclado con su papel hasta 3:1: Corazón #D17585,
   Respiración #6394C2, Cerebro #9683CC, Músculo #659B84 (la tinta queda a ≥ 4.8:1 sobre ella; la de 1 mm conserva su
   valor claro). (c) El botón principal, con el cursor encima, pasa a tinta 2 #555C6B con texto blanco (6.71:1).
3. **Logo.** La geometría es la del artboard «C · Banco de instrumentos» del lienzo: `viewBox="0 0 40 24"`,
   `<rect x="1" y="1" width="38" height="22" rx="4" fill="#1C2230"/>` y
   `<path d="M5 14 H12 L15 6 L18 19 L21 10 H35" fill="none" stroke="#E8590C" stroke-width="2"/>`, con «BIOCORE» en
   Archivo ancho 75, peso 800. En el kit v2 el logotipo va convertido a trazos.
4. **Íconos y SVG del kit v1.1.** En la fase 2 se recolorean de teal a tinta (`#0891b2` → `#1C2230`), mecánicamente;
   un redibujo con estilo propio queda para después. Cada página sigue con su ícono (`NAV_ICONS`).
5. **«Medir un tramo».** Solo reutiliza cálculos que ya existen, aplicados al tramo: duración del tramo (cálculo
   directo), número de latidos del detector actual y FC media del tramo con la misma fórmula que la tira completa
   (ECG); en los demás laboratorios, solo la duración y las métricas que su instrumento ya calcula sobre una ventana.
   Ningún número nuevo sin firma.
6. **Kit v1.1 y sus pruebas.** Conviven hasta que Luis apruebe el kit v2; entonces `test_tema_papel.py` y
   `test_tokens_marca_v11.py` pasan a comparar contra el kit v2 (cambio de la fuente de verdad, no relajación).

## 9. Respuestas de Luis (2026-12-24)

1. **Menú: «Con los 4 sistemas».** Bajo Laboratorios, cuatro entradas visibles que abren páginas que ya existen:
   Corazón → ECG (y la Variabilidad cardiaca se enlaza desde ahí y desde el espacio), Respiración → Respiración,
   Cerebro → EEG, Músculo → EMG. Fusión de sensores y Calculadoras siguen en la página Laboratorios. Ningún `url_path`
   nuevo; cambia la decisión del 2026-12-07 (siete espacios) en ese punto, y sus pruebas se actualizan para exigir los
   siete espacios más estas cuatro entradas.
2. **OmniCore: «Quitarlo».** La app lleva solo el logo de Biocore; OmniCore queda en los textos legales donde ya
   aparece (sin tocarlos).
3. **«Sí, sustituye y apruebo».** Esta identidad reemplaza los caminos A y C pendientes. Diseño aprobado; se construye
   por fases.

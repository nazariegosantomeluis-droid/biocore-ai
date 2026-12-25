# Kit de marca Biocore v2: papel por sistema

Manual breve. El diseño aprobado, con sus razones, está en `docs/evolution/11_IDENTIDAD_V2.md`. Los valores que mandan
están en `03-Color/biocore-tokens.json`. Se genera con `python tools/build_kit_v2.py` (este archivo se escribe a mano).

La app usa este kit desde la fase 2.

## Contenido

| Carpeta | Qué hay |
|---|---|
| `01-Logos/` | logo en color, sobre tinta, monocromo e isotipo (SVG, sin fuentes) |
| `02-Tipografias/` | fuentes `.woff2` variables, cada una con su `OFL.txt` |
| `03-Color/` | `biocore-tokens.json` |
| `04-Elementos-graficos/` | íconos «papel» del v1.1, en tinta; los sellos del v1.1, solo como historia |

## Logo

El isotipo es un rectángulo redondeado en tinta con un trazo de señal naranja (opción «banco de instrumentos»). El
logotipo es «BIOCORE» en Archivo, ancho 75, peso 800, convertido a trazos. La geometría del isotipo no se cambia.

| Archivo | Uso |
|---|---|
| `biocore-logo.svg` | sobre blanco |
| `biocore-logo-sobre-tinta.svg` | sobre tinta: rectángulo y letras en blanco |
| `biocore-logo-mono.svg` | una sola tinta; el trazo queda calado |
| `biocore-isotipo.svg` | solo favicon e ícono de la app |

El naranja `#E8590C` es solo de la marca: logo, ícono de la app y piezas de marca. No es color de interfaz ni de estado
y nunca va como texto (no llega a 4.5:1 sobre blanco).

## Color

| Papel | Valor | Uso |
|---|---|---|
| Fondo | `#FFFFFF` | página |
| Tinta | `#1C2230` | texto, trazos de señal, botón principal |
| Tinta 2 | `#555C6B` | texto secundario |
| Borde de control | `#868C98` | contorno de campos y botones (3.38:1 sobre blanco, WCAG 1.4.11) |
| Borde | `#D5D8DE` / `#E6E8EC` | separadores y adornos (no identifican un control) |

Estados clínicos, siempre con su palabra y sin parpadeo: estable `#1F6B4A`, atención `#9A5B00`, crítico `#A3182E`.

## Sistemas

| Sistema | Fuerte (gráficos) | Texto | Cuadrícula 5 mm | Cuadrícula 1 mm | Papel |
|---|---|---|---|---|---|
| Corazón | `#B3203A` | `#8E1A2F` | `#D17585` | `#F6DADA` | `#FFFAFA` |
| Respiración | `#1D64A6` | `#154C80` | `#6394C2` | `#DCE9F5` | `#F7FAFE` |
| Cerebro | `#5B3FAF` | `#46308A` | `#9683CC` | `#E7E0F5` | `#FAF8FE` |
| Músculo | `#23704F` | `#1A573D` | `#659B84` | `#DCEFE5` | `#F7FCF9` |

La cuadrícula de 5 mm es el fuerte del sistema mezclado con su papel hasta llegar a 3:1 sobre el papel (objeto gráfico,
WCAG 1.4.11); la tinta queda a ≥ 4.8:1 sobre ella. La de 1 mm subdivide la de 5 mm y conserva su valor claro (ajuste del
diseñador del 2026-12-24, §8.2 del diseño).

1. El color de un sistema siempre va con su nombre («Corazón · Laboratorio»), nunca solo.
2. Orienta (dónde estoy); no dice procedencia ni estado clínico.
3. La señal se dibuja en tinta sobre el papel de su sistema. El ECG conserva su escala fija (25 mm/s, 10 mm/mV); los
   demás laboratorios declaran la suya.
4. Integración (varias señales) usa tinta neutra y los colores de los sistemas que mezcla, cada uno rotulado.
5. Sin sombras proyectadas, sin vidrio sobre contenido, sin gradientes decorativos.

## Sellos de procedencia

El sello va en tinta, nunca en el color del sistema, y se distingue por forma y palabra. Las palabras de procedencia son
las de siempre; estas son las cuatro formas (§8.1 del diseño):

| Forma | Palabras |
|---|---|
| Contorno de tinta continuo (con la cita corta si la hay: «RCP 2017») | Medido, Validado por fuente, Referencia citada, Criterio BIOCORE |
| Contorno gris continuo | Cálculo directo, Calculado por modelo, derivados y FC acoplada (con su regla) |
| Contorno discontinuo | Simulación, Simulado (la palabra va también sobre el trazo) |
| Contorno punteado con la edad | Arrastre temporal (conserva su palabra de origen) |

Sin dato: sin sello, «Sin dato:» y el motivo en texto.

Los SVG de `04-Elementos-graficos/Sellos/` son los dibujos del v1.1 recoloreados y se conservan como historia: la app
no los usa. Dibuja cada sello como texto con estas formas (`seal_html` y `SEAL_FORM`, `app/utils/design_system.py`).

## Letra

| Uso | Familia |
|---|---|
| Títulos (600–700) | Schibsted Grotesk |
| Texto (400–600) | Atkinson Hyperlegible Next |
| Cifras y escalas | Atkinson Hyperlegible Mono |
| Solo el logotipo (ya en trazos; la app no la carga) | Archivo |

Las tres de la app están recortadas, pero **ninguna cubre todos los signos que aparecen en los textos de la app**.
Medido el 2026-12-24 contra esos textos (los que lee `tools/subset_fonts.py`), estos signos faltan en cada una:

| Fuente | Signos que no trae |
|---|---|
| Schibsted Grotesk | `Ψγδθλρστφχωᵗᵢ‑⁻₀ℹ⅓↩↻∈∛` |
| Atkinson Hyperlegible Next (normal e itálica) y Mono | `ΣΨαβγδθλρστφχωᵗᵢ‑′⁴⁵⁻₀ℹ⅓↑→↓↔↩↻∈∛` |
| Noto Sans (respaldo) | `↑→↓↔↩↻∈√∛∫≈≤≥` |

Además, ninguna de las cuatro trae emoji, ningún signo de U+2300 a U+23FF (como ⏳ ⏹) ni el combinante U+20E3. De
los demás recuadros, figuras y símbolos de U+2300 en adelante que aparecen en esos textos, el único cubierto es `○`
(U+25CB), que solo trae Schibsted Grotesk.

La app usa **Noto Sans** (la recortada de `app/static/marca/fuentes/`, con griego) y Schibsted Grotesk (flechas) como
respaldo en sus pilas de letra. Con eso quedan cubiertas las letras griegas (bandas θ y δ, χ) y los superíndices y subíndices. Noto Sans no
trae flechas: `↩↻∈∛` no los cubre ninguna de las cuatro, y `↑→↓↔` solo los trae Schibsted Grotesk; donde no haya letra
propia se verán con la del sistema.

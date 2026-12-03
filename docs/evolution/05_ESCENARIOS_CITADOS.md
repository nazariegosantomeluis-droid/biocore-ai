# Escenarios citados (validación de simulaciones, tanda R6, 2026-12-02)

**Decisión de Luis (2026-12-02):** «Estados citados»: cada escenario es uno o dos estados publicados (antes y después), sin trayectoria inventada; los que no tengan fuente se retiran. Antes: «Solo escenarios con cita y busca si hay más escenarios con cita… e impleméntalos».

Hasta esta tanda cada escenario era una trayectoria de 6 horizontes (ahora, 5 min, 30 min, 2 h, 24 h, 7 d) con cifras propias (`PENDING_VALIDATION`) y 13 campos que nadie leía fuera del motor (gasto cardiaco, estrés, cognición, EEG, fatiga, tono simpático, «salud global», «riesgo»…). Al UPS solo llegaban FC, HRV, FR, SpO₂ y IAH.

## Qué queda de cada escenario

Cada valor sale de la tabla o del resumen que se cita, tal cual (media o mediana, como lo da la fuente). Lo que la fuente no mide queda «sin dato» y no se escribe al UPS. El «HRV» (un número sin índice definido) se retira de todos.

| Escenario | Estados | FC (lpm) | FR (rpm) | SpO₂ (%) | IAH (/h) | Fuente (leída) |
|---|---|---|---|---|---|---|
| Sano | reposo en normoxia | 61.2 | 12.9 | 98.8 | — | Halliwill 2003, tablas 1 y 2 (texto completo); 12 adultos sanos, media ± EE |
| Hipoxia | normoxia → hipoxia isocápnica | 61.2 → 74.7 | 12.9 → 14.1 | 98.8 → 85.7 | — | Halliwill 2003 (el mismo estudio y las mismas personas) |
| Infección (nuevo) | infección sin sepsis, al llegar a urgencias | 90 | 18 | 97 | — | Wolfertz 2022, tabla 1 (texto completo), mediana, n = 1103 |
| Sepsis | sepsis · choque séptico (grupos distintos) | 99 · 110 | 18 · 20 | 96 · 94 | — | Wolfertz 2022, tabla 1, mediana, n = 133 y 42 |
| EPOC | exacerbación, al ingreso | 98 | 24 | sin dato | — | Flattet 2017, tabla 1 (texto completo), mediana, n = 335 y 322 |
| Apnea | AOS grave sin somnolencia (ESS ≤ 10), polisomnografía | sin dato | sin dato | 91 (media; mínima 78) | 55 | Bouloukaki 2025, tabla 2 (texto completo), media ± DE |
| Hipertensión | — | sin dato | sin dato | sin dato | — | Solo las referencias de presión ya citadas; no se encontró una FC de vigilia con cifra |
| FA, flutter, TSV, bradicardia sinusal | registro de reposo | mediana (p10–p90) de la FC medida en registros de PTB-XL con esa declaración | — | — | — | PTB-XL 1.0.3 (Wagner 2020), `ptbxl_12lead_validation.json` |

PTB-XL (FC medida por el analizador sobre los registros con esa declaración de cardiólogo): FA 89.9 (58.0–120.2, n = 40); flutter 140.4 (60.8–156.6, n = 37); TSV (SVTAC) 157.8 (127.3–181.7, n = 22); bradicardia sinusal 48.5 (43.8–57.9, n = 40); taquicardia sinusal 108.2 (101.7–121.5, n = 40; no es escenario del simulador: es el ritmo `SINUS_RHYTHM_TYPES` de la Academia, con la misma fuente). Son ECG de reposo de un hospital: la FA de PTB-XL es, sobre todo, FA con la frecuencia controlada.

## Retirados (sin fuente con cifras que se pudiera leer)

Ejercicio, estrés, ansiedad, fatiga y convulsión. Se buscó en PubMed y Consensus el 2026-12-02; lo encontrado daba umbrales o asociaciones, no los signos vitales de un grupo. Vuelven si aparece una fuente con su tabla.

## Fuentes

- Halliwill JR, Morgan BJ, Charkoudian N. Peripheral chemoreflex and baroreflex interactions in cardiovascular regulation in humans. *J Physiol* 2003;552(Pt 1):295–302. PMID 12897165, doi:10.1113/jphysiol.2003.050708 (PMC2343329).
- Wolfertz N, Böhm L, Keitel V, Hannappel O, Kümpers P, Bernhard M, Michael M. Epidemiology, management, and outcome of infection, sepsis, and septic shock in a German emergency department (EpiSEP study). *Front Med* 2022;9:997992. PMID 36325382, doi:10.3389/fmed.2022.997992 (PMC9618593).
- Flattet Y, et al. Determining prognosis in acute exacerbation of COPD. *Int J Chron Obstruct Pulmon Dis* 2017;12:467–475. PMID 28203070, doi:10.2147/COPD.S122382 (PMC5293360).
- Bouloukaki I, et al. Polysomnography differences between sleepy and non-sleepy obstructive sleep apnea (OSA) patients. *Healthcare* 2025;13(5):478. PMID 40077040, doi:10.3390/healthcare13050478 (PMC11898945).
- Wagner P, Strodthoff N, Bousseljot R-D, et al. PTB-XL, a large publicly available electrocardiography dataset. *Sci Data* 2020;7:154. PMID 32451379, doi:10.1038/s41597-020-0495-6.

## Cómo se implementa

- `src/clinical/cited_scenarios.py` es la fuente única: cada escenario con sus estados, cada valor con su fuente.
- `SimulationEngine.simulate_scenario` devuelve los estados citados (uno o dos), no 6 horizontes; el horizonte de cada valor en el UPS es el nombre del estado.
- Los escenarios de arritmia conservan la variabilidad declarada, ahora dentro del rango p10–p90 citado.
- La presión del lazo cerrado de la sepsis solo se calcula en el estado «choque séptico» (antes: horizontes de 24 h y 7 d).

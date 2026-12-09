# Conducción cardiaca y marcas P, QRS y T: borrador para firma

**Estado: BORRADOR, SIN FIRMA.** Nada de este documento se muestra en la app. Lo preparó Claude el 2026-12-09 a pedido
de Luis («Investiga si se puede citar con algún artículo de PubMed o algo así»), para los pasos 1 y 3 del recorrido de
aprendizaje del ECG (visión 2027). Fuentes buscadas en PubMed el mismo día.

## Parte 1. Tema «Conducción cardiaca» (paso 1: aprende la actividad eléctrica)

**Respuesta corta: sí se puede citar.** La fuente principal es una revisión de acceso abierto con texto completo en PubMed
Central, y una segunda revisión aporta una frase desde su resumen. Cada frase propuesta lleva la cita literal de la que
sale. El tema completo es corto a propósito: las dos fuentes se centran en genética y anatomía, no en un curso de
fisiología, y no propongo nada que no digan.

### Fuentes

| Clave propuesta | Referencia | Acceso |
|---|---|---|
| [PF2011] | Park DS, Fishman GI. The cardiac conduction system. *Circulation*. 2011;123(8):904–915. doi:[10.1161/CIRCULATIONAHA.110.942284](https://doi.org/10.1161/CIRCULATIONAHA.110.942284). PMID 21357845; PMC3064561 | Texto completo leído en PMC |
| [A2009] | Anderson RH, Yanni J, Boyett MR, Chandler NJ, Dobrzynski H. The anatomy of the cardiac conduction system. *Clin Anat*. 2009;22(1):99–113. doi:[10.1002/ca.20700](https://doi.org/10.1002/ca.20700). PMID 18773472 | Solo el resumen |

### Texto propuesto, con su cita literal

| Capa | Frase propuesta | Cita literal |
|---|---|---|
| Idea | Un grupo de células del corazón está especializado en generar el impulso eléctrico y llevarlo de las aurículas a los ventrículos: es el sistema de conducción [A2009]. | «A population of myocytes is specialized so as to generate the cardiac impulse and then to conduct it from the atrial to the ventricular chambers. This population has become known as the conduction system.» (resumen) |
| Mecanismo | Sus partes se dividen en los nodos, que generan el impulso, y el sistema de His-Purkinje, que lo propaga [PF2011]. | «The functional components of the CCS can be broadly divided into the impulse generating nodes and the impulse propagating His-Purkinje system.» (Introducción) |
| Mecanismo | El nodo sinusal está en la unión de la aurícula derecha con la vena cava superior [PF2011]. | «…its head located sub-epicardially at the junction of the right atrium and the superior vena cava and its tail extending 10–20mm along the crista terminalis.» (Diseases of Automaticity) |
| Mecanismo | El automatismo del marcapasos se debe a la despolarización diastólica espontánea de la fase 4, que lleva la membrana al umbral y genera potenciales de acción rítmicos [PF2011]. | «Pacemaker automaticity is due to spontaneous diastolic depolarization of phase 4, which depolarizes the membrane to threshold potential generating rhythmic action potentials.» |
| Detalle | El nodo auriculoventricular conduce lento; una vía accesoria que lo puentea preexcita el ventrículo y en el ECG da un PR corto y un QRS empastado, la «onda delta» [PF2011]. | «…an accessory pathway (bundle of Kent) that bypasses the normal slow conduction through the AVN… manifesting as a short PR and a slurred QRS complex, or "delta wave", on the ECG.» (Diseases of Accessory Conduction) |
| Detalle | El bloqueo de la conducción puede ocurrir en cualquier nivel del sistema: bloqueo de salida sinoauricular, bloqueo AV, bloqueo infrahisiano o bloqueo de rama [PF2011]. | «Conduction block can occur at any level of the CCS and can manifest as SA exit block, AV block, infra-Hisian block, or bundle-branch block.» (Diseases of Conduction Block) |

**Unión con lo ya firmado:** el tema 3 firmado ya dice que la P corresponde a la despolarización auricular y el QRS a la
ventricular [MCM]. Este tema contaría el camino del impulso que produce esa secuencia, sin repetirla.

**Lo que este borrador no dice, porque estas fuentes no lo dicen:** frecuencias propias de cada marcapasos,
velocidades de conducción, tiempos de cada segmento ni la relación PR y nodo AV en cifras. Si las quieres, hay que
buscar otra fuente.

### Hoja de firma, parte 1

- [ ] Firmo el texto tal como está.
- [ ] Firmo con cambios (anótalos aquí).
- [ ] No lo firmo.

Al firmarlo, el tema se agrega a `learn_theory.py` y al catálogo de Temas como «Conducción cardiaca», y las claves
[PF2011] y [A2009] a la Bibliografía.

## Parte 2. Marcar P, QRS y T sobre el ECG simulado (paso 3: reconoce los componentes)

**Respuesta corta: sí, pero la cita no es la que parecía.** Hallazgos:

1. **El artículo existe y está en PubMed:** McSharry PE, Clifford GD, Tarassenko L, Smith LA. A dynamical model for
   generating synthetic electrocardiogram signals. *IEEE Trans Biomed Eng*. 2003;50(3):289–294.
   doi:[10.1109/TBME.2003.808805](https://doi.org/10.1109/TBME.2003.808805). PMID 12669985. PubMed solo tiene el
   resumen: el texto completo es de IEEE y no está en PMC, así que no pude leer su tabla de parámetros.
2. **El generador de Biocore es una variante, no el modelo tal cual** (`src/signals/ecg/dynamic_ecg_generator.py`).
   Usa las posiciones angulares fijas θ_P = −π/3, θ_Q = −π/12, θ_R = 0 y θ_S = π/12. La posición de la T cambia con la
   FC (`_theta_t_bazett`, una regla de BIOCORE), y las amplitudes están en mV (P 0.15, Q −0.20, R 1.50, S −0.40,
   T 0.40), no son las del artículo.
3. **Por eso, marcar las ondas no necesita una cita fisiológica: describe el código.** La marca diría dónde coloca cada
   onda el generador, no dónde está la onda en un corazón. Es honesto si el rótulo lo dice así. Atribuirle esas
   posiciones a McSharry 2003 sí requiere leer su tabla primero.

### Rótulo propuesto

> «P, QRS y T marcadas donde las coloca el generador de BIOCORE (variante del modelo de McSharry et al. 2003; la T se
> desplaza con la FC por una regla propia). No son ondas detectadas.»

Con una fuente real (MIT-BIH, PTB-XL, placa) solo se marca la R que detecta el detector. En 12 derivaciones se pueden
marcar el inicio de la P, el QRS y el final de la T que ya mide `twelve_lead_measure.py`, validado con PTB-XL.

### Hoja de firma, parte 2

- [ ] Firmo el rótulo y las marcas en la simulación.
- [ ] Antes, consigue el PDF de McSharry 2003 para comparar sus parámetros con los de BIOCORE.
- [ ] No marcar ondas en la simulación.

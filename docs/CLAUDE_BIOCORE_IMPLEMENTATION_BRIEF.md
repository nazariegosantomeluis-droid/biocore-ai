# BIOCORE AI — MASTER IMPLEMENTATION BRIEF FOR CLAUDE

**Documento:** Especificación maestra de implementación  
**Proyecto:** BIOCORE AI  
**Repositorio:** https://github.com/nazariegosantomeluis-droid/biocore-ai  
**Idioma de trabajo:** Español  
**Objetivo:** Modernizar y unificar BIOCORE como una plataforma coherente de fisiología humana, investigación y aprendizaje asistido por IA.

---

# 1. INSTRUCCIÓN PRINCIPAL PARA CLAUDE

Actúa como arquitecto de software senior, ingeniero frontend especializado en React y TypeScript, diseñador de producto SaaS y especialista en visualización de datos científicos.

Tu misión es transformar BIOCORE AI en una plataforma que se perciba como un producto tecnológico profesional, cohesivo y avanzado.

No debes limitarte a cambiar colores, agregar tarjetas o mejorar algunas páginas. Debes trabajar sobre la experiencia completa del producto: navegación, jerarquía visual, arquitectura frontend, consistencia entre módulos, presentación de información científica, interacción y organización.

El resultado debe sentirse como un **Advanced AI Operating System para fisiología humana**.

La experiencia elegida es:

- Hybrid Workspace OS + Command Center integrado.
- Desktop-first.
- Tema oscuro.
- Densidad visual equilibrada.
- Navegación persistente.
- Contexto de paciente y sesión compartido.
- Laboratorios científicos integrados en una misma experiencia.
- Inteligencia artificial como una capa transversal, no como una sección aislada.

## Regla fundamental

No destruyas BIOCORE para reconstruirlo desde cero.

Primero entiende el código existente. Después diseña una estrategia de evolución incremental que preserve los motores científicos, las validaciones, los datos, los modelos y los flujos que ya funcionan.

La prioridad es mejorar la experiencia sin comprometer la integridad científica.

# 2. CONTEXTO REAL DEL PROYECTO

BIOCORE AI es un laboratorio digital de fisiología humana orientado a la enseñanza de medicina y ciencias de la salud.

El repositorio contiene diferentes áreas relacionadas con aplicación, fisiología, clínica, señales, visualización, educación, hardware, documentación y pruebas.

La documentación pública describe:

- Digital Twin OS.
- Learning Hub.
- Clinical Hub.
- Laboratorio 3D.
- Unified Physiological State (UPS).
- Motor hemodinámico en Python.
- Procesamiento de ECG, EEG, EMG y HRV.
- Herramientas de análisis multisensor.
- Biomarcadores y calculadoras clínicas.
- Narración mediante IA opcional.
- Pruebas con pytest.

La regla científica fundamental de BIOCORE es:

**Cada dato debe declarar su procedencia. BIOCORE nunca debe inventar un valor para completar información faltante.**

La UPS es la fuente única de verdad del estado fisiológico del paciente. Los dominios documentados incluyen:

1. Cardiovascular.
2. Respiratorio.
3. Neurológico.
4. Muscular.

Los valores pueden proceder de mediciones, simulaciones, referencias clínicas citadas, derivaciones o cálculos de modelos. Si un cálculo no puede realizarse por falta de señal o información, debe declararse como no disponible y explicar el motivo.

La IA debe explicar información respaldada por datos y herramientas deterministas. No debe inventar mediciones ni reemplazar los motores científicos.

**Fuentes iniciales que debes inspeccionar:**

- README.md
- CLAUDE.md
- AGENTS.md
- ARCHITECTURE.md
- CHANGELOG.md
- SETUP.md
- docs/
- app/
- domain/physiology/
- biomedical/
- clinical/
- signals/
- visualization/
- educational/
- tests/
- requirements.txt

La documentación pública confirma la organización general, pero no sustituye la inspección del código real. Debes verificar las implementaciones antes de decidir qué conservar, modificar o reemplazar.

# 3. FASE CERO: AUDITORÍA OBLIGATORIA

Antes de escribir código:

1. Inspecciona todo el repositorio.
2. Identifica el punto de entrada real de la aplicación.
3. Identifica cómo se construye la navegación actual.
4. Identifica los hubs, páginas y laboratorios existentes.
5. Localiza los motores científicos y sus dependencias.
6. Identifica cómo se construye y actualiza la UPS.
7. Identifica el modelo de datos de pacientes.
8. Localiza los gráficos, visualizadores y componentes reutilizables.
9. Inspecciona las pruebas actuales.
10. Identifica los módulos que están incompletos, duplicados o desconectados.
11. Comprueba las versiones reales de las dependencias.
12. Identifica qué funcionalidades dependen de servicios externos o claves API.

No presupongas que React, Vite o FastAPI ya están instalados. Verifica el stack actual.

## Entregable de auditoría

Genera un documento que contenga:

- Arquitectura actual.
- Mapa de carpetas.
- Mapa de páginas y módulos.
- Dependencias principales.
- Flujos de datos.
- Estado de los motores científicos.
- Componentes reutilizables existentes.
- Problemas de UX/UI observados.
- Problemas técnicos encontrados.
- Riesgos de migración.
- Funcionalidades que no deben romperse.
- Recomendaciones de arquitectura.

Distingue entre:
- Verificado en código.
- Documentado, pero no verificado en implementación.
- Propuesto.
- Desconocido.

No afirmes que una funcionalidad funciona si no has podido comprobarla.

# 4. VISIÓN DEL PRODUCTO

BIOCORE debe evolucionar hacia un entorno integrado en el que el usuario pueda:

- Consultar el estado de un paciente o gemelo digital.
- Explorar órganos y sistemas fisiológicos.
- Modificar escenarios fisiológicos.
- Analizar señales biomédicas.
- Ejecutar herramientas científicas.
- Revisar resultados y su procedencia.
- Aprender mediante casos y ejercicios.
- Consultar explicaciones de BIOCORE Intelligence.
- Visualizar anatomía y modelos 3D.
- Mantener el contexto al cambiar de módulo.

El usuario no debe sentir que está entrando en aplicaciones distintas cada vez que cambia de sección.

Debe existir una identidad visual y funcional compartida.

# 5. ARQUITECTURA DE EXPERIENCIA: WORKSPACE OS

La aplicación debe organizarse en cinco espacios principales.

## 5.1 Command Center

Será la pantalla inicial y centro de operaciones.

Debe mostrar:

- Resumen del sistema.
- Paciente o gemelo digital activo.
- Estado fisiológico resumido.
- Indicadores cardiovasculares.
- Indicadores respiratorios.
- Indicadores neurológicos.
- Indicadores musculares.
- Actividad reciente.
- Últimos análisis.
- Escenarios activos.
- Accesos rápidos a laboratorios.
- Acceso a BIOCORE Intelligence.
- Alertas y estados del sistema.
- Información no disponible, cuando corresponda.

No conviertas el Command Center en un dashboard lleno de números decorativos.

Cada indicador debe tener significado, unidad, procedencia y estado.

## 5.2 Digital Twin Workspace

Debe reunir la experiencia del gemelo digital.

Secciones:

- Patient Overview.
- Organ Systems.
- Scenarios.
- Physiological Timeline.
- 3D Anatomy.
- Physiological State.
- Simulation Results.

Debe permitir entender cómo cambia el organismo ante diferentes escenarios.

No implementes simulaciones ficticias. Conecta las interacciones con los motores reales existentes.

## 5.3 Research & Labs Workspace

Debe reunir los laboratorios científicos.

Secciones:

- ECG Lab.
- EEG Lab.
- EMG Lab.
- HRV Analysis.
- Respiratory Lab.
- Multisensor Fusion.
- Biomarkers Lab.
- Clinical Calculators.
- Patient Pipeline.

Cada laboratorio debe compartir una estructura de interfaz:

1. Encabezado y descripción.
2. Selección de paciente o registro.
3. Carga o selección de señal.
4. Controles del análisis.
5. Visualización de datos.
6. Resultados.
7. Procedencia y metodología.
8. Limitaciones.
9. Exportación, si existe una función real que la soporte.

Los laboratorios deben mantener sus algoritmos y validaciones existentes.

## 5.4 Learning Workspace

Debe centralizar:

- Learning Paths.
- Clinical Cases.
- Quiz.
- Biblioteca.
- Material educativo.
- Historial de aprendizaje.
- Retroalimentación.

Debe existir continuidad entre aprendizaje y Digital Twin cuando sea posible.

## 5.5 BIOCORE Intelligence

Debe proporcionar una interfaz coherente para consultar y explicar información de BIOCORE.

Debe incluir:

- Conversación.
- Contexto del paciente activo.
- Historial de consultas, si está implementado.
- Herramientas deterministas disponibles.
- Referencias y fuentes.
- Explicación de resultados.
- Distinción entre datos y explicaciones generadas por IA.

La IA no puede crear valores fisiológicos ni inventar resultados de laboratorio.

Si la API de IA no está disponible, mostrar el estado real del servicio. No simular una respuesta exitosa.

# 6. ESTRUCTURA DE NAVEGACIÓN PROPUESTA

Rutas objetivo sugeridas:

## General
- /
- /system/settings
- /system/diagnostics

## Digital Twin
- /twin
- /twin/patient
- /twin/organs
- /twin/scenarios
- /twin/timeline
- /twin/3d

## Research
- /research
- /research/ecg
- /research/eeg
- /research/emg
- /research/hrv
- /research/respiratory
- /research/multisensor
- /research/biomarkers
- /research/calculators

## Learning
- /learning
- /learning/paths
- /learning/cases
- /learning/quiz
- /learning/library

## Intelligence
- /intelligence
- /intelligence/history

Estas rutas son una arquitectura objetivo, no una afirmación sobre las rutas existentes.

Antes de implementarlas, crea un mapa entre rutas actuales, páginas actuales y destinos propuestos.

No elimines páginas útiles solo para hacer coincidir el repositorio con esta lista.

# 7. APP SHELL GLOBAL

Todas las áreas deben compartir una estructura común.

## Sidebar

Ancho objetivo:
- Expandida: 248 px.
- Compacta: 72 px.

Debe incluir:

- Logotipo BIOCORE.
- Command Center.
- Digital Twin.
- Research & Labs.
- Learning.
- Intelligence.
- System.
- Estado del sistema.
- Acceso a preferencias.

Debe permitir contraerse y expandirse.

## Topbar

Altura objetivo: 64 px.

Debe incluir:

- Breadcrumbs.
- Búsqueda global.
- Command Palette.
- Indicador del paciente activo.
- Estado de conexión.
- Acceso a perfil o preferencias, si existe ese concepto en el producto.

## ContextBar

Altura objetivo: 52–64 px.

Debe mostrar el contexto actual:

- Paciente activo.
- Sesión.
- Escenario.
- Fuente de datos.
- Estado del análisis.

El contexto debe mantenerse al navegar entre módulos cuando sea válido.

Cambiar de paciente debe actualizar los datos dependientes y evitar mostrar información del paciente anterior.

## Área de contenido

Debe tener:

- Encabezados consistentes.
- Jerarquía clara.
- Espaciado uniforme.
- Contenedores reutilizables.
- Estados de carga.
- Estados vacíos.
- Estados de error.
- Estados de información no disponible.

# 8. DESIGN SYSTEM

La dirección visual es:

**Advanced AI Operating System.**

Características:

- Dark UI.
- Profesional.
- Científica.
- Moderna.
- Sobria.
- Alta legibilidad.
- Densidad equilibrada.
- Visualizaciones con protagonismo.
- Sin decoración innecesaria.

## Paleta inicial propuesta

### Backgrounds
- Primary: #080E18
- Secondary: #0C1523
- Tertiary: #101A29

### Surfaces
- Surface 1: #152337
- Surface 2: #19283A
- Surface 3: #22344A

### Borders
- Primary: #293B50
- Subtle: #1C2B3D

### Accents
- Cyan: #54D8EF
- Intelligence: #8B9CFF

### Semantic
- Success: #45C9A2
- Warning: #F1C56B
- Danger: #F07885
- Info: #69B8EF

### Typography
- Primary: #EAF1F8
- Secondary: #A6B7C9
- Muted: #778BA1

Estos valores son una propuesta inicial. Comprueba contraste, legibilidad y consistencia antes de adoptarlos globalmente.

## Componentes base

Construye componentes reutilizables para:

- Button.
- IconButton.
- Input.
- Select.
- Tabs.
- Dialog.
- Dropdown.
- Tooltip.
- Badge.
- Card.
- MetricCard.
- DataTable.
- EmptyState.
- LoadingState.
- ErrorState.
- Alert.
- PageHeader.
- Breadcrumbs.
- SectionHeader.

No dupliques componentes con pequeñas variaciones de estilo en cada módulo.

# 9. COMPONENTES ESPECÍFICOS DE BIOCORE

## Shell
- AppShell.
- Sidebar.
- WorkspaceNav.
- Topbar.
- ContextBar.
- CommandPalette.
- WorkspaceLayout.
- SplitPanel.

## Visualización
- ChartPanel.
- SignalViewer.
- AnatomyViewer.
- Timeline.
- ResultPanel.
- ActivityFeed.

## Ciencia y evidencia
- PhysiologicalValue.
- ProvenanceBadge.
- EvidenceCard.
- EvidencePanel.
- SourceReference.
- ExplanationPanel.
- UnavailableState.

Los componentes científicos deben representar explícitamente la procedencia de cada dato.

# 10. PROCEDENCIA Y CONTRATOS CIENTÍFICOS

Esta sección es obligatoria y tiene prioridad sobre cualquier decisión estética.

Cada valor fisiológico debe conservar su procedencia.

Categorías que deben poder distinguirse:

- measured
- simulated
- reference
- derived
- model_calculated
- unavailable

La representación interna debe adaptarse al modelo real existente. No crees una segunda fuente de verdad.

Un contrato objetivo orientativo podría contener:

- value
- unit
- provenance
- status
- confidence
- sourceId
- modelVersion
- updatedAt
- unavailableReason

Ejemplo conceptual:

{
  "value": null,
  "unit": "mmHg",
  "provenance": "unavailable",
  "status": "unavailable",
  "unavailableReason": "Insufficient signal data"
}

Es un ejemplo de diseño de contrato, no un formato que debas imponer sin inspeccionar el modelo actual.

Reglas:

1. No rellenar valores faltantes.
2. No sustituir datos no disponibles por ceros.
3. No presentar referencias como mediciones.
4. No presentar simulaciones como datos reales.
5. No presentar heurísticas como diagnósticos.
6. No ocultar limitaciones metodológicas.
7. Mantener unidades.
8. Mantener referencias y fuentes.
9. Diferenciar cálculos de modelos y derivaciones.
10. Mostrar la razón de indisponibilidad.

El frontend presenta información; no debe convertirse en un motor fisiológico paralelo.

# 11. ARQUITECTURA TÉCNICA OBJETIVO

La arquitectura recomendada es híbrida.

## Frontend

Evaluar:

- React.
- TypeScript.
- Vite.
- Tailwind CSS.
- shadcn/ui.
- Lucide.
- Zustand para estado de interfaz.
- TanStack Query para estado remoto.
- Plotly o ECharts para visualizaciones, según las necesidades de cada laboratorio.

No instales todo automáticamente. Primero comprueba qué existe y justifica cada dependencia nueva.

## Backend

Preservar Python como entorno de los motores científicos.

Evaluar FastAPI como capa de servicios si realmente mejora la integración.

Posibles dominios de API:

- Patients.
- UPS.
- Signals.
- Labs.
- Scenarios.
- Learning.
- Intelligence.
- Evidence.
- Sessions.

REST puede cubrir operaciones habituales. SSE puede evaluarse para actualizaciones progresivas o eventos.

No migres algoritmos científicos a JavaScript.

## Organización frontend propuesta

frontend/src/
- app/
- shell/
- design-system/
- workspaces/
- domain/
- services/
- stores/
- hooks/
- lib/
- types/
- styles/

Adapta la estructura a las convenciones reales del repositorio. No crees una estructura paralela innecesaria.

## Estado

Zustand:
- Sidebar.
- Preferencias visuales.
- Contexto de navegación.
- Estado temporal de interfaz.

TanStack Query:
- Pacientes.
- UPS.
- Resultados.
- Señales.
- Escenarios.
- Datos del servidor.

La UPS y los motores científicos siguen siendo la autoridad de los datos fisiológicos.

# 12. INTERACCIONES Y EXPERIENCIA

Implementa:

- Ctrl/Cmd + K: abrir Command Palette.
- Escape: cerrar overlays.
- Ctrl/Cmd + B: contraer o expandir Sidebar.
- Navegación con contexto persistente.
- Breadcrumbs funcionales.
- Estados activos de navegación.
- Feedback visual de carga.
- Mensajes de error comprensibles.
- Confirmación para acciones destructivas.
- Navegación por teclado.
- Tooltips en iconos no evidentes.

No agregues controles que parezcan funcionales pero no ejecuten ninguna acción real.

Si una funcionalidad todavía no existe, mostrarla como no disponible o dejarla fuera de la interfaz hasta que esté implementada.

# 13. PANTALLAS PRIORITARIAS

Implementar primero:

1. Command Center.
2. Digital Twin Overview.
3. Patient Workspace.
4. Research & Labs Overview.
5. Un laboratorio representativo, preferentemente ECG Lab si su implementación permite integrarlo sin riesgo.
6. Learning Workspace.
7. BIOCORE Intelligence.
8. 3D Laboratory.
9. System Settings y Diagnostics.

Cada pantalla debe tener:

- Diseño consistente.
- Jerarquía visual.
- Estados de carga, error y vacío.
- Datos reales o datos de demostración claramente etiquetados.
- Contexto compartido.
- Diseño adaptable.
- Accesibilidad básica.

No inventes datos para llenar dashboards. Si utilizas datos de demostración, identifícalos de manera inequívoca.

# 14. RESPONSIVE DESIGN

La prioridad es desktop.

Breakpoints de referencia:

- 1440 px o superior: experiencia completa.
- 1200–1439 px: ajustar espacios.
- 1024–1199 px: navegación más compacta.
- 768–1023 px: reorganizar paneles.
- Menos de 768 px: experiencia móvil esencial.

No reduzcas simplemente toda la interfaz para móvil.

Reorganiza paneles, tablas, visualizaciones y navegación para mantener su utilidad.

# 15. ESTRATEGIA DE MIGRACIÓN

Usa una estrategia incremental tipo Strangler.

No reemplaces toda la aplicación de una vez.

No conviertas la arquitectura final en una colección de iframes.

No retires Streamlit hasta que exista una alternativa comprobada para cada funcionalidad que se vaya a migrar.

Fases:

1. Auditoría.
2. Design System.
3. App Shell.
4. Context System.
5. Command Center.
6. Integración de servicios.
7. Migración progresiva de laboratorios.
8. Digital Twin.
9. Learning.
10. Intelligence.
11. 3D Laboratory.
12. Consolidación y pruebas.

Durante la transición, los flujos existentes deben continuar funcionando.

# 16. PLAN DE IMPLEMENTACIÓN

## Fase 0 — Auditoría
Entregables:
- Inventario técnico.
- Mapa de módulos.
- Mapa de dependencias.
- Riesgos.
- Plan de migración.

No modificar código funcional durante esta fase salvo correcciones necesarias y autorizadas.

## Fase 1 — Foundation Release
Construir:
- Design tokens.
- Componentes base.
- App Shell.
- Sidebar.
- Topbar.
- ContextBar.
- Navegación.
- Command Palette.

Resultado: una estructura visual coherente que pueda alojar los módulos.

## Fase 2 — Command Center
Construir:
- Vista general.
- Contexto de paciente.
- Resumen UPS.
- Actividad.
- Accesos a laboratorios.
- Estados de procedencia.

Resultado: una pantalla inicial útil, conectada a datos reales.

## Fase 3 — Integración científica
- Definir contratos de integración.
- Conectar UPS.
- Conectar pacientes.
- Conectar señales y resultados.
- Mantener validaciones.
- Preservar trazabilidad.

## Fase 4 — Workspaces
Migrar gradualmente:
- Digital Twin.
- Research & Labs.
- Learning.
- Intelligence.
- 3D Laboratory.

## Fase 5 — Hardening
- Accesibilidad.
- Rendimiento.
- Pruebas.
- Errores.
- Responsive.
- Documentación.
- Seguridad.

Estimación inicial orientativa: 10–14 semanas, sujeta a la auditoría, el tamaño real del equipo y el estado del repositorio. No prometas ese plazo sin evaluar el trabajo.

# 17. PRUEBAS Y VALIDACIÓN

Antes de aceptar cambios:

- Ejecutar las pruebas existentes.
- Añadir pruebas de componentes.
- Añadir pruebas de navegación.
- Verificar contratos de API.
- Verificar estados de carga y error.
- Verificar procedencia.
- Verificar estados unavailable.
- Verificar que cambiar de paciente no mezcle datos.
- Verificar que los resultados científicos no cambien.
- Verificar que los flujos Streamlit sigan funcionando.

No cambies resultados científicos para que coincidan con el diseño de una pantalla.

La equivalencia científica debe comprobarse con pruebas y fixtures existentes, no por inspección visual.

# 18. SEGURIDAD, PRIVACIDAD Y LICENCIAS

- No exponer claves API en frontend.
- No introducir secretos en el repositorio.
- No enviar datos de pacientes a servicios externos sin autorización y controles apropiados.
- Respetar los permisos y límites de acceso.
- No registrar información sensible innecesariamente.
- Revisar dependencias y licencias.
- Mantener atribuciones y referencias científicas.
- Respetar la licencia actual del proyecto y sus componentes de terceros.

No cambies el modelo de privacidad ni la política de uso de datos sin documentar las implicaciones.

# 19. CRITERIOS DE ACEPTACIÓN

El trabajo se considera exitoso cuando:

1. BIOCORE tiene una identidad visual coherente.
2. La navegación es consistente entre módulos.
3. El usuario puede identificar dónde está y qué contexto está activo.
4. El Command Center proporciona una visión útil.
5. Los laboratorios conservan su funcionamiento científico.
6. La UPS sigue siendo la única fuente de verdad fisiológica.
7. Cada dato conserva procedencia.
8. Los valores no disponibles se representan correctamente.
9. La IA no inventa resultados.
10. Los módulos pueden evolucionar sin duplicar componentes.
11. La aplicación funciona en desktop y se adapta a pantallas menores.
12. Los flujos existentes siguen funcionando.
13. Las pruebas pasan o las regresiones están documentadas.
14. La documentación explica cómo ejecutar y mantener la nueva arquitectura.

# 20. REGLAS DE TRABAJO PARA CLAUDE

Estas reglas son obligatorias:

**A. Inspecciona antes de modificar.** No inventes archivos, componentes, endpoints ni modelos.

**B. Planifica antes de ejecutar.** Presenta los cambios propuestos y sus dependencias.

**C. Trabaja incrementalmente.** Evita reescrituras masivas.

**D. Conserva el motor científico.** No traslades lógica fisiológica al frontend.

**E. No dupliques la fuente de verdad.** La UPS mantiene su autoridad.

**F. No simules funcionalidades.** Si algo no está conectado, decláralo.

**G. Mantén la compatibilidad.** No rompas los flujos actuales.

**H. Documenta decisiones.** Explica por qué eliges una tecnología o estructura.

**I. Verifica los resultados.** Ejecuta pruebas y comprueba las funcionalidades.

**J. No ocultes problemas.** Informa limitaciones, errores y trabajo pendiente.

## Protocolo de ejecución

Para cada fase:

1. Explica el objetivo.
2. Enumera los archivos que planeas crear o modificar.
3. Explica los riesgos.
4. Implementa un bloque pequeño y coherente.
5. Ejecuta las pruebas relevantes.
6. Corrige regresiones.
7. Resume los cambios.
8. Actualiza documentación.
9. Indica qué queda pendiente.

No declares una fase terminada si sus criterios de aceptación no se cumplen.

# 21. PRIMER OBJETIVO: FOUNDATION RELEASE

No intentes migrar toda BIOCORE en el primer cambio.

El primer resultado funcional debe incluir:

- Una identidad visual unificada.
- App Shell.
- Sidebar.
- Topbar.
- ContextBar.
- Design System.
- Navegación inicial.
- Command Center.
- Contexto de paciente.
- Estados de datos y procedencia.
- Integración inicial con datos reales cuando sea seguro.

Si todavía no se puede conectar un módulo, mostrar un estado de integración pendiente. No inventar datos.

La versión actual de BIOCORE debe seguir siendo ejecutable.

# 22. FORMATO DEL INFORME FINAL DE CLAUDE

Al terminar cada fase, informa:

## Resumen
Qué se implementó y por qué.

## Archivos
Archivos creados, modificados y eliminados.

## Arquitectura
Decisiones técnicas y justificación.

## Funcionalidad
Qué puede hacer el usuario ahora.

## Pruebas
Qué pruebas se ejecutaron y sus resultados.

## Compatibilidad
Qué se comprobó sobre la aplicación existente.

## Limitaciones
Qué no funciona todavía y por qué.

## Siguiente fase
Qué debe hacerse después.

---

# INSTRUCCIÓN FINAL

Construye BIOCORE como un producto integrado, no como un conjunto de páginas independientes.

La experiencia debe combinar la claridad de un sistema operativo profesional, la capacidad de un laboratorio científico y la utilidad de una plataforma de aprendizaje.

El diseño debe ser moderno, pero la ciencia debe seguir siendo rigurosa.

La prioridad no es mostrar más información: es organizar mejor la información existente, hacerla comprensible, trazable y útil.

**BIOCORE debe sentirse como un único entorno inteligente para explorar, analizar, simular y aprender fisiología humana, sin sacrificar nunca la honestidad de sus datos.**
"""Retiro de la presión arterial y el gasto cardiaco del lazo cerrado propio (tanda R11, 2026-12-03; Art. I).

Decisión firmada por Luis el 2026-12-03 («resuelve las abiertas (firmo todo)», sobre el inventario
`docs/evolution/04_INVENTARIO_VALIDACION.md`): el lazo cerrado de `domain/physiology/hemodynamics/` (Windkessel RCR,
barorreflejo proporcional propio, Frank-Starling, techo diastólico y capacitancia venosa) es propio y no está validado,
así que ninguna página muestra, guarda ni califica contra su presión arterial ni su gasto cardiaco. Lo reemplazará el
modelo de Ursino 1998, implementado con sus parámetros publicados y probado contra su respuesta publicada al estímulo
del seno carotídeo; mientras tanto, cada lugar que mostraba esas cifras dice «sin dato» con este motivo.

El código de `domain/` sigue ahí, sin llamadores en la app, hasta que Ursino lo reemplace (su retiro del repositorio es
decisión de Luis, regla 7). Este módulo es el ÚNICO texto del retiro: las páginas lo leen de aquí.
"""

from __future__ import annotations

URSINO_1998 = ("Ursino M. Interaction between carotid baroregulation and the pulsating heart: a mathematical model. "
               "Am J Physiol. 1998;275(5):H1733-47. PMID 9815081, doi:10.1152/ajpheart.1998.275.5.H1733")
URSINO_DOI_URL = "https://doi.org/10.1152/ajpheart.1998.275.5.H1733"

RETIRED_REASON = ("el lazo cerrado hemodinámico propio de BIOCORE se retiró el 2026-12-03 porque no tiene un modelo "
                  "publicado y validado; lo reemplazará el modelo de Ursino 1998 (PMID 9815081) con sus parámetros "
                  "publicados")

PA_LABEL = "presión arterial calculada"
CO_LABEL = "gasto cardiaco calculado"


def render_retired(what: str = PA_LABEL) -> None:
    """«Sin dato» con el motivo del retiro, en el componente único de la plataforma."""
    from app.utils.design_system import render_no_data

    render_no_data(what, RETIRED_REASON)

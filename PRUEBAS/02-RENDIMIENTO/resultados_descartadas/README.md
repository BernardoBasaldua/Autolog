# Historial de corridas descartadas

Estas 16 carpetas conservan evidencia previa a la comparación. Trece corridas comenzaron en espera moderna de Windows y tres pasaron el control de energía, pero preceden a la preparación por variantes. La serie comparable y el Excel se alimentan de `resultados/`.

El control de validez usa el registro Kernel-Power. El evento 506 indica entrada en espera moderna y el 507 indica salida. `suspendida_al_inicio: true` invalida la corrida aunque se registren cero eventos durante su intervalo. En este archivo, el control de las corridas invalidadas se calculó retroactivamente. La fecha y la hora del nombre corresponden a la hora local.

| Carpeta | `valida` | Eventos durante la corrida | Motivo del descarte | Evidencia |
|---|---|---:|---|---|
| `20261205-1329_smoke3` | `true` | 0 | PBKDF2 con el plan completo, anterior a la serie organizada por variantes. | [Validez](20261205-1329_smoke3/validez.json) · [HTML](20261205-1329_smoke3/reporte_html/index.html) |
| `20261205-1331_carga_10` | `true` | 0 | PBKDF2 con el plan completo, anterior a la serie organizada por variantes. | [Validez](20261205-1331_carga_10/validez.json) · [HTML](20261205-1331_carga_10/reporte_html/index.html) |
| `20261205-1424_pico_login_100` | `true` | 0 | PBKDF2 con el plan completo, anterior a la serie organizada por variantes. | [Validez](20261205-1424_pico_login_100/validez.json) · [HTML](20261205-1424_pico_login_100/reporte_html/index.html) |
| `20261205-1738_carga_100` | `false` | 0 | El equipo ya estaba en espera moderna al inicio. | [Validez](20261205-1738_carga_100/validez.json) · [HTML](20261205-1738_carga_100/reporte_html/index.html) |
| `20261205-1749_estres_25` | `false` | 0 | El equipo ya estaba en espera moderna al inicio. | [Validez](20261205-1749_estres_25/validez.json) · [HTML](20261205-1749_estres_25/reporte_html/index.html) |
| `20261205-1750_estres_50` | `false` | 0 | El equipo ya estaba en espera moderna al inicio. | [Validez](20261205-1750_estres_50/validez.json) · [HTML](20261205-1750_estres_50/reporte_html/index.html) |
| `20261205-1751_estres_100` | `false` | 0 | El equipo ya estaba en espera moderna al inicio. | [Validez](20261205-1751_estres_100/validez.json) · [HTML](20261205-1751_estres_100/reporte_html/index.html) |
| `20261205-1752_estres_150` | `false` | 0 | El equipo ya estaba en espera moderna al inicio. | [Validez](20261205-1752_estres_150/validez.json) · [HTML](20261205-1752_estres_150/reporte_html/index.html) |
| `20261205-1753_estres_200` | `false` | 0 | El equipo ya estaba en espera moderna al inicio. | [Validez](20261205-1753_estres_200/validez.json) · [HTML](20261205-1753_estres_200/reporte_html/index.html) |
| `20261205-1754_estres_300` | `false` | 0 | El equipo ya estaba en espera moderna al inicio. | [Validez](20261205-1754_estres_300/validez.json) · [HTML](20261205-1754_estres_300/reporte_html/index.html) |
| `20261205-1756_estres_60` | `false` | 0 | El equipo ya estaba en espera moderna al inicio. | [Validez](20261205-1756_estres_60/validez.json) · [HTML](20261205-1756_estres_60/reporte_html/index.html) |
| `20261205-1757_estres_75` | `false` | 0 | El equipo ya estaba en espera moderna al inicio. | [Validez](20261205-1757_estres_75/validez.json) · [HTML](20261205-1757_estres_75/reporte_html/index.html) |
| `20261205-1758_estres_90` | `false` | 0 | El equipo ya estaba en espera moderna al inicio. | [Validez](20261205-1758_estres_90/validez.json) · [HTML](20261205-1758_estres_90/reporte_html/index.html) |
| `20261205-1800_estres_75_rep2` | `false` | 2 | El equipo ya estaba en espera moderna al inicio. También hubo cambios de estado durante el intervalo. | [Validez](20261205-1800_estres_75_rep2/validez.json) · [HTML](20261205-1800_estres_75_rep2/reporte_html/index.html) |
| `20261205-1802_estres_60_rep2` | `false` | 2 | El equipo ya estaba en espera moderna al inicio. También hubo cambios de estado durante el intervalo. | [Validez](20261205-1802_estres_60_rep2/validez.json) · [HTML](20261205-1802_estres_60_rep2/reporte_html/index.html) |
| `20261206-0254_estres_90_rep2` | `false` | 0 | El equipo ya estaba en espera moderna al inicio. | [Validez](20261206-0254_estres_90_rep2/validez.json) · [HTML](20261206-0254_estres_90_rep2/reporte_html/index.html) |

## Descartadas el 23/12/2026

Siete carpetas más, de la preparación del entorno en otra PC y de la prueba de las herramientas nuevas (gráfico de actividad y botón Detener). Ninguna se descartó por espera moderna: fallaron por problemas del entorno o fueron pruebas. Las corridas válidas de esa jornada (`20261223-1037_carga_10_argon2` y `20261223-1103_rampa_500_argon2`) siguen en `resultados/`.

| Carpeta | `valida` | Motivo del descarte |
|---|---|---|
| `20261207-1551_carga_10_argon2` | sin `validez.json` | 20 errores HTTP 500 de Django (`UnicodeEncodeError`): los `print()` con emojis de `usuarios/views.py` fallaban con la consola de Windows en cp1252. El script se cortó antes de terminar. |
| `20261221-1602_carga_10_argon2` | `true` | El muestreador de CPU y memoria (CIM) no respondió en 15 segundos y el script abortó antes de lanzar JMeter. No hay resultados. |
| `20261221-1634_carga_10_argon2` | `true` | Mismo problema del muestreador CIM. No hay resultados. |
| `20261223-0837_carga_10_argon2` | `true` | Mismo problema del muestreador CIM. No hay resultados. |
| `20261223-0839_carga_10_argon2` | `true` | Corrida completa, pero con los mismos 20 errores HTTP 500 por los emojis. Se repitió a las 10:37 tras quitar los `print()` y forzar `PYTHONUTF8=1`. |
| `20261223-1122_rampa_500_argon2` | sin `validez.json` | Rampa interrumpida después de JMeter: no tiene validez, resumen ni gráfico. La rampa válida es la de las 11:03. |
| `20261223-1228_prueba_detener_argon2` | `true` | Prueba del botón Detener del gráfico en vivo (se cortó a mano a los 48 s). No es una corrida de medición. |

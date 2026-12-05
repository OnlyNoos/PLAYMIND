# PLAYMIND 0.7.0 · Segunda prueba de cinco meses

5 de diciembre de 2026 · 200 perfiles ficticios · 151 días por escenario · Semilla 26120506.

Se repitieron los perfiles de 0.6.1 con la misma biblioteca sintética, gustos, horarios, actividad y reglas de abandono. Cada simulación ejecutó el servicio de PLAYMIND para repartir manos y registrar acciones. El escenario exigente aumenta la sensibilidad a una mala sesión. Los recuentos que siguen son resultados de un modelo de comportamiento. La disposición a recomendar y las supuestas partidas y desinstalaciones se calculan con reglas. La nueva ficha personal y el uso deliberado de «Jugar ya» se comprobaron por separado para mantener comparable la conducta automática de los perfiles.

## Uso y permanencia

| Resultado entre 200 perfiles | 0.6.1 principal | 0.7.0 principal | 0.6.1 exigente | 0.7.0 exigente |
| --- | ---: | ---: | ---: | ---: |
| Volvieron al menos un segundo día | 200 | 200 | 200 | 200 |
| Conservaron la app instalada al final | 180 | 181 | 171 | 173 |
| Se la quedaron instalada y la usaron en el quinto mes | 180 | 181 | 171 | 173 |
| La desinstalaron | 20 | 19 | 29 | 27 |
| Pasaron los últimos 30 días sin usarla | 20 | 17 | 28 | 26 |
| La recomendarían al acabar el estudio | 106 | 106 | 82 | 78 |
| Partidas según el modelo | 7.107 | 7.217 | 6.939 | 7.031 |

En 0.7.0 los usuarios activos a lo largo de los cinco meses fueron 200, 196, 193, 187 y 183 en el escenario principal. En el exigente fueron 200, 194, 187, 177 y 174. La cohorte «Turnos cambiantes» conservó 18 de 25 instalaciones en el principal y 17 de 25 en el exigente, los valores más bajos de la versión. Su margen más claro sigue estando en sesiones breves y predecibles.

## Fricciones en el escenario principal

| Lo que se pudo contar | 0.6.1 | 0.7.0 |
| --- | ---: | ---: |
| As de Mood con modalidad distinta de la pedida | 8 de 5.512 (0,15 %) | 0 de 5.509 |
| Mood sin carta | 0 | 8 de 5.517 solicitudes (0,15 %) |
| As de Mood más exigente de lo que permitía el perfil | 480 de 5.512 (8,7 %) | 416 de 5.509 (7,6 %) |
| As de Mood con duración superior al margen del modelo | 578 de 5.512 (10,5 %) | 591 de 5.509 (10,7 %) |
| As que requería instalación en una mano corta | 1.109 de 5.330 (20,8 %) | 1.020 de 5.383 (18,9 %) |
| Mano corta ofrecida sin un juego instalado | 745 de 5.330 (14,0 %) | 732 de 5.383 (13,6 %) |
| Elecciones interrumpidas por el coste de instalar | 1.053 de 9.253 (11,4 %) | 1.013 de 9.320 (10,9 %) |
| Manos ofrecidas con una o dos cartas | 56 | 395 |
| Reaperturas con la misma mano | 4 de 3.822 (0,10 %) | 8 de 3.899 (0,21 %) |

La nueva versión retiene ligeramente mejor a estos perfiles y elimina el desajuste observado de modalidad. Aumentan las manos pequeñas y algunas consultas se quedan sin cartas. La duración real de una buena sesión sigue dependiendo del juego y de cómo lo juegue la persona. Las etiquetas aproximan ese dato y en esta repetición su error subió dos décimas. La rotación tiene margen en bibliotecas muy filtradas. La mejora de uso tampoco se traduce en más recomendaciones al final del escenario exigente.

## Contraste con la aplicación

- Se verificaron el filtro reversible «Jugar ya», la persistencia de la ficha personal, la conservación del contexto de Mood al volver a repartir y el descarte de cartas mediante pruebas de interfaz y de servicio. El diagnóstico pasó a indicar cuándo faltan horas actualizadas y registra por separado una elección desde Biblioteca, una sugerencia y una solicitud de apertura.
- Con una copia de la biblioteca de 714 juegos, 261 títulos sirvieron arte oficial desde la caché local de Steam. Una carátula de 460 px se comprobó también con las peticiones externas bloqueadas en Chromium. La ausencia de imágenes en las bibliotecas sintéticas era un dato inventado del modelo. El resto de títulos conserva las fuentes remotas conocidas y la ficha con iniciales cuando falta la imagen oficial.
- La interfaz pasó la comprobación de desbordamiento horizontal en seis vistas y doce tamaños de ventana, entre 320 × 568 y 3840 × 2160. El ejercicio de navegación incluyó guardar una ficha, cambiar filtros, reabrir la mesa y usar la ruleta.

## Datos y reproducción

[Estudio anterior](informe.md) · [Resultado principal](resultado-0.7.json) · [Escenario exigente](resultado-0.7-exigente.json) · [Comparativa y decisiones](../comparativa-y-decisiones-0.7.md)

Desde la raíz del proyecto:

```powershell
py -3.12 docs/estudio-uso-5-meses/simular.py --version 0.7.0 --out docs/estudio-uso-5-meses/resultado-0.7.json
py -3.12 docs/estudio-uso-5-meses/simular.py --version 0.7.0 --strict --out docs/estudio-uso-5-meses/resultado-0.7-exigente.json
```

# PLAYMIND — Competencia y precio

VERSIÓN 1.0 · 26-11-2026 · Estado: **recomendación, decides tú**

## 1. ¿Existe algo parecido?

Sí, y conviene saberlo antes de fijar precio. Nadie hace exactamente lo mismo, pero hay muchas piezas sueltas, y casi todas son gratis.

| Producto | Qué hace | Precio | Diferencia con PLAYMIND |
| --- | --- | --- | --- |
| **Steam «Play Next»** | Estante dentro de la biblioteca de Steam que sugiere juegos tuyos poco jugados, con aprendizaje automático | Gratis, integrado | Solo Steam; solo aparece si tienes juegos con muy pocas horas; sin estado de ánimo, sin feedback fino, sin explicación más allá de «juegos similares» |
| **Playnite** | Biblioteca unificada de código abierto (Steam, Epic, GOG, EA, Battle.net…), local, con selector aleatorio | Gratis (MIT), sin muro de pago | Es un gestor y lanzador; su selector es aleatorio puro, sin recomendar por gustos |
| **GOG Galaxy 2.0** | Une todas tus bibliotecas en una sola | Gratis | Gestor de biblioteca; las recomendaciones son de la tienda GOG, no de tus juegos de todas las plataformas |
| **PlusOnePlay** | Ordena tus juegos de Steam por gustos, ánimo y tiempo disponible, explica la elección y la lanza | Sin precio publicado | **El más parecido en concepto.** Solo Steam |
| **Raycast «Next Game»** | Lee tu Steam en local y recomienda qué jugar | Gratis (donaciones) | Solo Steam y solo macOS |
| PlayThis, Unplayed | Webs que importan tu Steam y recomiendan con IA | Gratis | Web, solo Steam, recomendaciones de IA generativa |
| Apps móviles (NextPlay, PlayNxt, Backlog…) | Seguimiento manual del backlog, a veces por ánimo | Gratis con compras | Hay que meter los juegos a mano; no leen tu PC |

**Hueco real de PLAYMIND**, que hoy nadie cubre entero:

1. **Todas las plataformas del PC, sin cuentas ni contraseñas.** En tu equipo une 913 juegos de Steam, Epic, GOG, Ubisoft y Riot (52 duplicados fusionados), leídos en segundos.
2. **Recomendación explicable** («se parece a FF XII, que te gustó») en vez de una caja negra o el azar puro.
3. **Mood con compuerta de gustos**: si estás cansado, te propone algo tranquilo que te gusta, no un juego cualquiera.
4. **Ruleta honesta** con candidatos filtrados.
5. **Personalidad**: MINDY, la estética y el tono. En una categoría de herramientas grises, esto es lo que se recuerda.
6. **Local y privado.**

**Riesgos honestos:**

- Valve puede mejorar Play Next cuando quiera.
- La comunidad de Playnite podría hacer una extensión parecida.
- Dependemos de dos fuentes no documentadas: la página de la tienda de Steam para las etiquetas y la base de datos de GOG Galaxy para las demás plataformas. Pueden romperse con una actualización.

## 2. ¿5 € o gratis?

**Mi recomendación: gratis, pero no «gratis y ya está».** Gratis con apoyo voluntario, y la parte de pago reservada para quien sí paga por herramientas: los streamers.

Por qué **no** cobraría 5 € al lanzar:

- **La competencia directa es gratis**: Play Next viene en Steam, y Playnite y GOG Galaxy son gratis. El que duda entre pagar y no pagar se queda con lo gratis.
- **La ironía del público objetivo.** Quien tiene 300 juegos de Epic sin tocar, muchos regalados, es justo quien menos quiere pagar por otra cosa más.
- **Lo que vale ahora mismo no es el dinero, sino el feedback.** La métrica clave del Documento 02 (¿jugaste lo que elegiste?) solo se calibra con muchos usuarios reales. 1.000 usuarios gratis valen más que 50 compras.
- **Riesgo legal y técnico.** Leer la página de la tienda de Steam y la base de datos de GOG Galaxy es razonable en una herramienta gratuita para uso personal. Venderlo hace que cualquier cambio de Valve o GOG pase de molestia a problema con clientes de pago.
- **Para tu estudio, PLAYMIND es escaparate.** Una herramienta gratis, simpática y útil para jugadores de PC genera visibilidad y seguidores para tus juegos. Eso encaja con tu objetivo de vivir de esto mejor que 5 € puntuales.
- **Ahorro en la firma del instalador.** Si lo publicas como código abierto, puedes optar a la firma de código gratuita de SignPath Foundation, la misma que usa Playnite. Sin firma, Windows SmartScreen asusta a los usuarios al instalar.

Lo que **sí** propongo:

| Fase | Qué | Precio |
| --- | --- | --- |
| 1.0 | PLAYMIND completo: Decidir, Ruleta, Mood, todas las plataformas | **Gratis** |
| 1.0 | Apoyo voluntario: itch.io «paga lo que quieras» (mínimo 0 €, sugerido 3 €) y Ko-fi | Voluntario |
| 1.x | «Pack de MINDY» (aspectos de la mascota y temas de color) para quien apoye | 2–3 € o recompensa de apoyo |
| 2.0 | **Edición Streamer** (Nivel C del Doc. 01): ruleta en directo con votación del chat de Twitch, overlay para OBS, moderación | **4,99 € pago único** |

Por qué funciona el corte: **el jugador nunca paga por que le recomienden** (coherente con el Doc. 01 §19: el motor no va tras un muro de pago), y **el streamer paga por algo que le da contenido y lo usa en público**, que es además publicidad gratuita del producto.

**Cuándo replantear cobrar por la versión base:** si la versión gratuita llega a varios miles de usuarios activos y se pide insistentemente en Steam, se puede valorar publicarla allí a 2,99–4,99 €, manteniendo gratis la versión de itch.io o GitHub. No lo decidiría antes de tener esos datos.

## 3. Siguiente paso concreto

1. Terminar la 1.0 en Tauri (Documentos 04 y 05).
2. Página en itch.io y vídeo corto de 30 segundos de la ruleta y las cartas: es lo más compartible.
3. Publicar en r/patientgamers, r/pcgaming, r/Steam y foros de Playnite. Esa audiencia vive el problema del backlog.
4. Medir con el diagnóstico local (sin telemetría) y con encuestas voluntarias.

## Fuentes

- [Steam Play Next (GameSpot)](https://www.gamespot.com/articles/steams-newest-feature-helps-you-dig-through-your-b/1100-6477317/)
- [Playnite](https://playnite.link)
- [Playnite: firma con SignPath (README)](https://raw.githubusercontent.com/JosefNemec/Playnite/master/README.md)
- [GOG Galaxy 2.0 (PC Gamer)](https://www.pcgamer.com/gogs-new-app-is-the-best-way-to-merge-steam-epic-battlenet-and-everything-else)
- [PlusOnePlay (Product Hunt)](https://www.producthunt.com/p/plusoneplay)
- [Raycast Next Game](https://www.raycast.com/glct26/next-game)
- [PlayThis (Product Hunt)](https://www.producthunt.com/products/playthis)
- [Unplayed (Product Hunt)](https://www.producthunt.com/products/unplayed)
- [PlayNxt (App Store)](https://apps.apple.com/app/id6757089064)

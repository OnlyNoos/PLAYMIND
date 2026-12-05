# PLAYMIND — Prototipo de referencia del motor

Motor y aplicación de escritorio de PLAYMIND. El [Documento 02](../docs/02-recommendation-engine.md) recoge el diseño histórico de las recomendaciones.

## Requisitos

Python 3.10 o superior. Sin dependencias externas.

## Ejecutar las pruebas

```powershell
py -3.12 -m unittest discover -s prototype/tests -v
```

## Archivos

| Archivo | Contenido |
| --- | --- |
| `engine.py` | Motor completo: fichas (§3), perfil (§4), puntuación (§5), filtros (§6), Mood (§7), selección (§8), explicaciones (§9), feedback (§10) |
| `tag_map.json` | Tabla etiqueta → dimensiones/atributos. **Borrador**: recalibrar con datos reales del spike de Steam |
| `synthetic.py` | 36 arquetipos de juego y 6 jugadores sintéticos con gusto oculto |
| `tests/test_engine.py` | 22 pruebas: invariantes, calidad y escenarios (§11, §14) |
| `tests/test_ui.py` | 11 pruebas del servidor: rutas, ruleta, plataformas, flujo completo y seguridad local |
| `ui.py` + `ui/` | **Interfaz local** (solo 127.0.0.1): Decidir, Ruleta, Mood, Biblioteca, Perfil y Ajustes, con MINDY. Fuentes incluidas (OFL), sin depender de Google |
| `service.py` | Capa común de la CLI y la interfaz; en el producto serán los comandos de Tauri |
| `cli.py` | Versión de consola con las mismas acciones |
| `library_io.py` | Carga `spike/out/library.json` y guarda tu estado en `spike/out/state.json` |
| `export_fixtures.py` / `fixtures/` | Casos entrada→salida esperada para la versión Rust |

## Cómo portarlo a Rust

1. Portar `build_features`, `build_profile`, `score_game`, `recommend` y `explain` una a una, como funciones puras.
2. Cargar `tag_map.json` y `engine.toml` en tiempo de ejecución (no compilarlos dentro del código).
3. Exportar desde este prototipo los casos de `tests/` como *fixtures* JSON (entrada + salida esperada) y usarlos como pruebas de regresión en Rust: las dos implementaciones deben dar el mismo resultado.

## Interfaz: decisiones de diseño

- **«El reino del tablero»** combina fondos de aspecto gouache, masas de color coral y ciruela, cel shading y motivos de ajedrez. La paleta parte de la estética de *No Game No Life* y la iconografía es propia de PLAYMIND.
- **Las recomendaciones son cartas con significado**. El As es la apuesta segura, el Rey es una alternativa y el Comodín es un descubrimiento. Conservan reparto, recogida, barajado, descarte, giros de fichas y reacciones. La mesa se puede desactivar en Ajustes.
- **MINDY**, el cuervo de la corona ladeada y el dado, conserva sus frases y reacciones (Doc. 01 §9).
- Fuentes: Dela Gothic One y M PLUS Rounded 1c, incluidas en `ui/fonts` (licencia SIL OFL, ver `OFL.txt`). Funcionan sin conexión.
- **Ruleta**: el motor elige 6 u 8 candidatos que pasan los filtros; la rueda decide con física y azar criptográfico, casillas iguales. Los nombres se recortan midiendo con la fuente real para no salirse de la casilla.
- Seguridad: solo escucha en 127.0.0.1, rechaza otros `Host`, las acciones exigen una cabecera propia y hay una política CSP estricta.

### Arte de la versión 0.5.0

Las ilustraciones se generaron con ImageGen integrado y se empaquetan localmente en `ui/art`. La dirección final por recurso fue la siguiente.

| Recurso | Dirección de ilustración |
| --- | --- |
| `reino-del-tablero.webp` | Fondo anime 3:1. Un solo caballo de ajedrez monumental a la derecha mira hacia el título. Terraza con suelo ajedrezado, una torre lejana sobre una isla flotante y un banco de nubes coral, con aire ciruela a la izquierda. Gouache mate, perspectiva clara y luz de atardecer de una sola dirección. |
| `mindy.webp` | Cuervo de cuerpo entero en tres cuartos. Pico puntiagudo, ceja expresiva, ojo aguamarina, corona ladeada y dado marfil. Tres tonos de pluma, sombras duras por bloques, borde frambuesa y silueta legible a tamaño pequeño. Fondo transparente. |
| `cartas-de-animo.webp` | Fondo vertical con tres cartas marfil en abanico, pintadas con un sol coral, una luna turquesa y un rombo rosado. Una sola arcada de fondo y nubes sobre un mar lavanda, textura de gouache y luz desde arriba a la derecha. |
| `dorso-del-mazo.webp` | Dorso 2:3 impreso en tintas mates. Un perfil de cuervo en coral enmarcado por un rombo cálido, con dos pequeños acentos menta y un damero muy tenue. Debe conservar la silueta al animar el mazo a tamaño pequeño. |
| `escenario-ruleta.webp` | Tablero cuadrado visto desde arriba. Damero rosa y ciruela alrededor de un círculo oscuro, doble filete coral y un rombo melocotón en cada punto cardinal. El centro queda libre para la rueda SVG. |
| `portada-reserva.webp` | Fondo 2:1 para juegos sin portada. Centro ciruela despejado para la inicial, nubes mates y tablero en perspectiva en esquinas opuestas con dos rombos de color. |

En la 0.6.1, `terraza-nocturna.webp` pasa a ser el fondo de la aplicación. ImageGen integrado generó una terraza de ajedrez 16:9 al anochecer, en gouache mate, con un tablero discreto en perspectiva, dos capas de nubes malva y una sola torre en el extremo derecho. La franja superior oscura da contraste a textos y paneles.

El icono de escritorio usa dos cartas desplegadas, una cian detrás y otra ciruela y magenta con un rombo facetado de damero. Se generó como silueta plana con fondo transparente y se empaquetó para Windows desde 16 hasta 256 píxeles.

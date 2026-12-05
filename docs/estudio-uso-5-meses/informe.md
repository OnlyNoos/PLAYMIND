# PLAYMIND · Estudio simulado de cinco meses

Diciembre de 2026 · PLAYMIND 0.6.1 · 200 perfiles ficticios · 151 días por escenario.

La revisión posterior se documenta en el [seguimiento de PLAYMIND 0.7.0](seguimiento-0.7.md).

El estudio ejecutó el servicio real de PLAYMIND sobre bibliotecas generadas. Los datos sobre retorno, desinstalación, partida e intención de recomendar proceden de reglas de simulación. La población ya estaba interesada en probar la aplicación y las oportunidades de juego son supuestos del modelo. Los números sirven para comparar fricciones y orientar una prueba con usuarios reales.

## Cuántos vuelven, se quedan y lo recomendarían

| Resultado entre los 200 perfiles | 0.5.0 de referencia | 0.6.1 principal | 0.6.1 exigente |
| --- | ---: | ---: | ---: |
| Vuelven en otro día al menos una vez | 157 (78,5 %) | 200 (100,0 %) | 200 (100,0 %) |
| Lo conservan instalado al cierre | 139 (69,5 %) | 180 (90,0 %) | 171 (85,5 %) |
| Lo conservan y lo usan en el quinto mes | 139 (69,5 %) | 180 (90,0 %) | 171 (85,5 %) |
| Lo conservan sin usarlo en el quinto mes | 0 (0,0 %) | 0 (0,0 %) | 0 (0,0 %) |
| Lo desinstalan durante los cinco meses | 61 (30,5 %) | 20 (10,0 %) | 29 (14,5 %) |
| Sin uso en los últimos 30 días | 59 (29,5 %) | 20 (10,0 %) | 28 (14,0 %) |
| Responderían que lo recomendarían | 80 (40,0 %) | 106 (53,0 %) | 82 (41,0 %) |

La desinstalación y la falta de uso se pueden solapar. Alguien puede usar la aplicación a principios del último mes y desinstalarla antes del cierre. La recomendación es una sola respuesta virtual al final, con predisposición individual y peso de las partidas conseguidas. Las personas que abren más veces no acumulan intentos adicionales de responder.

## Evolución mensual

| Mes virtual | Usuarios 0.5.0 | Usuarios 0.6.1 principal | Usuarios 0.6.1 exigente | Sesiones 0.6.1 principal |
| --- | ---: | ---: | ---: | ---: |
| Enero | 157 | 200 | 200 | 2.260 |
| Febrero | 154 | 195 | 194 | 2.030 |
| Marzo | 151 | 191 | 188 | 2.339 |
| Abril | 143 | 184 | 177 | 1.999 |
| Mayo | 141 | 180 | 172 | 2.159 |

## Qué ocurre al elegir una partida

| Métrica | 0.5.0 | 0.6.1 principal | 0.6.1 exigente |
| --- | ---: | ---: | ---: |
| Sesiones que acaban en una elección | 7.315/8.458 (86,5 %) | 9.253/10.787 (85,8 %) | 8.916/10.528 (84,7 %) |
| Solicitudes de apertura aceptadas | 6.666/7.315 (91,1 %) | 8.416/9.253 (91,0 %) | 8.118/8.916 (91,0 %) |
| Elecciones que acaban en partida simulada | 5.576/7.315 (76,2 %) | 7.107/9.253 (76,8 %) | 6.939/8.916 (77,8 %) |
| As sin instalar en una sesión corta | 1.651/4.104 (40,2 %) | 1.109/5.330 (20,8 %) | 1.075/5.184 (20,7 %) |
| Sesión corta con ninguna carta instalada | 691/4.104 (16,8 %) | 745/5.330 (14,0 %) | 726/5.184 (14,0 %) |
| As de Mood con modalidad incompatible | 737/4.407 (16,7 %) | 8/5.512 (0,1 %) | 8/5.380 (0,1 %) |
| As de Mood más largo de lo que permite el hueco | 738/4.407 (16,7 %) | 578/5.512 (10,5 %) | 557/5.380 (10,4 %) |
| As de Mood demasiado exigente para la sesión | 349/4.407 (7,9 %) | 480/5.512 (8,7 %) | 472/5.380 (8,8 %) |
| Decidir devuelve los mismos títulos que la mano anterior | 11/2.897 (0,4 %) | 4/3.822 (0,1 %) | 3/3.725 (0,1 %) |
| Cartas con carátula oficial no disponible según el modelo | 2.677/21.912 (12,2 %) | 3.414/27.923 (12,2 %) | 3.353/27.237 (12,3 %) |

## Fricciones que conviene vigilar

- **El tiempo de instalación sigue importando.** En el escenario principal hubo 1.053 elecciones cuya instalación no cabía o superaba la paciencia del perfil. El mayor valor del cambio está en desplazar esas descargas fuera del As cuando existe una opción adecuada ya instalada.
- **Mood aún depende de la precisión de las fichas.** La primera ejecución de la 0.6.0 detectó 743/5.621 (13,2 %) recomendaciones demasiado exigentes. En la 0.6.1, Mood prioriza juegos que entran en la energía y atención marcadas y avisa cuando hay pocas opciones. El modelo final registra 480/5.512 (8,7 %). Las etiquetas de Steam, GOG y otras tiendas siguen siendo aproximaciones sobre cómo se juega.
- **Elegir compañía reduce opciones si faltan fichas fiables.** Hubo 56 manos con una o dos cartas en el escenario principal. Cuando hay coincidencias verificables, Mood conserva el modo solicitado aunque haya pocos candidatos.
- **Una carátula de reserva hace falta incluso con varias fuentes.** La disponibilidad simulada de portadas es una variable de catálogo. La comprobación de red se realizó aparte, con portadas reales y con el navegador sin acceso a los servidores de imágenes.
- **Los catálogos pequeños pueden repetir cartas.** La rotación evita la mano anterior al abrir si hay suficientes candidatos. En una sesión corta puede conservar un juego instalado que sea la única opción adecuada. La ruleta y los filtros estrictos también reducen la variedad.

## Comportamiento según el tipo de vida

| Cohorte de 25 perfiles | Vuelven | Conservan instalada | La recomendarían | Partidas simuladas |
| --- | ---: | ---: | ---: | ---: |
| Turnos cambiantes | 25 | 18 | 13 | 634 |
| Familia y poco tiempo | 25 | 21 | 13 | 558 |
| Estudios y exámenes | 25 | 23 | 9 | 795 |
| Teletrabajo | 25 | 24 | 15 | 966 |
| Noches con amigos | 25 | 23 | 16 | 901 |
| Coleccionistas | 25 | 22 | 14 | 991 |
| Fin de semana | 25 | 24 | 12 | 793 |
| Juego frecuente | 25 | 25 | 14 | 1.469 |

## Metodología y comprobaciones

- Cada escenario recorre a las mismas 200 personas entre el 1 de enero y el 31 de mayo de 2027, fechas virtuales. Cada perfil combina horarios, plataforma, disponibilidad, tolerancia a instalar, un gusto oculto y variaciones diarias de energía, concentración y compañía. Hay ocho cohortes de vida y seis familias de gustos, con variación individual.
- El motor recibe bibliotecas ficticias, historial y etiquetas incompletas. Cada uso llama a Decidir, Mood o Ruleta. El modelo elige según gustos, tiempo de sesión, energía, compañía e instalación. Luego registra una elección en el servicio real. La apertura de lanzadores y el juego efectivo se simulan. Se usa una semilla común para comparar las versiones.
- El escenario exigente aumenta el umbral para elegir, la probabilidad de desinstalar ante fallos y la exigencia de la respuesta de recomendación. Ambas pruebas de la 0.6.1 dan una primera sesión a cada perfil. En la referencia se admite abandono durante la espera inicial. La diferencia entre ambas versiones en primeras sesiones depende de esa hipótesis.
- La prueba de interfaz recorrió seis pantallas en 12 tamaños, incluidos 960 × 640, 2560 × 1080 y 3840 × 2160. También se verificaron la vuelta desde la bandeja con mano renovada, las portadas de Riot y GOG, el recurso local al bloquear la red y dos fases consecutivas de biblioteca. La prueba se hizo en el equipo actual, con una configuración solo Steam y otra con varias plataformas.

La semilla reproducible es 26120506. El script admite `--strict` y `--baseline --source RUTA`. El segundo usa los módulos de la 0.5.0. El resultado por persona permite recalcular cada total.

[Simulador](simular.py) · [0.6.1 principal](resultado-0.6.json) · [0.6.1 exigente](resultado-0.6-exigente.json) · [Referencia 0.5.0](resultado-0.5.json)

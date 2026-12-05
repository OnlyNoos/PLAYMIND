# PLAYMIND — Revisión crítica del Documento 01

VERSIÓN 1.0 · 22-11-2026 · Estado: **propuestas pendientes de tu aprobación**

Este documento no modifica el Documento 01. Recoge lo que he encontrado al analizarlo a fondo: incoherencias internas, ambigüedades, riesgos técnicos que el documento da por resueltos y decisiones que conviene cerrar antes de programar. Cada punto termina con una **propuesta** concreta. Las que afectan al motor ya están incorporadas al Documento 02, marcadas como tales.

---

## Veredicto general

El documento es bueno donde suelen fallar los proyectos personales: tiene alcance cerrado, criterios de parada, una lista explícita de lo que no se hace y una regla de oro (B no retrasa A, C no condiciona la arquitectura). Eso vale más que cualquier diagrama.

Sus debilidades no están en el producto, sino en **dos supuestos técnicos que el documento trata como resueltos y no lo están**:

1. **Que podemos obtener la biblioteca completa de Steam sin fricción.** No es trivial (punto R1).
2. **Que existen metadatos con las 12 dimensiones de 0 a 5.** No existen en ninguna fuente. Hay que derivarlas, y de esa derivación depende casi toda la calidad del recomendador (punto R2).

Ninguna de las dos cosas se resuelve diseñando. Se resuelven probando con una biblioteca real. Por eso mi única objeción seria al plan es el orden: **antes de cerrar el Documento 03 hace falta un spike técnico de 1–2 días** que lea una biblioteca Steam real y mida cuánta información útil se consigue. El Documento 02 que acompaña a esta revisión está diseñado para funcionar con cualquier resultado razonable de ese spike, pero sus números por defecto deberán recalibrarse con él.

---

## A. Riesgos técnicos no resueltos

### R1 — Acceso a la biblioteca de Steam

El documento dice «API y datos locales» y, en errores, «Cuenta privada → solicita los permisos necesarios». Steam no tiene un sistema de permisos que una app de escritorio pueda solicitar. La situación real, **a verificar en el spike**:

| Fuente | Qué da | Problema |
| --- | --- | --- |
| Archivos locales de Steam (`libraryfolders.vdf`, `appmanifest_*.acf`) | Juegos instalados, rutas, tamaño | Solo instalados, no la propiedad completa |
| `userdata/<id>/config/localconfig.vdf` | Última ejecución y tiempo de juego por app (al menos de lo jugado en esa cuenta) | Formato no documentado oficialmente; puede cambiar |
| Steam Web API (`GetOwnedGames`) | Propiedad completa y horas totales | Requiere clave de API y que los detalles de juego del perfil sean públicos |

El problema de la Web API para una app distribuida: **no se puede incrustar una clave de desarrollador en el ejecutable** (quedaría expuesta). Las opciones son: (a) que el usuario genere su propia clave (fricción alta en el onboarding), (b) un servidor intermedio (rompe «local-first» y «sin servicios»), (c) depender del perfil público con alguna vía sin clave, si existe y es estable.

**Propuesta:** el MVP funciona en dos niveles. **Nivel local** (sin configuración): instalados + horas + última ejecución desde archivos locales. **Nivel completo** (opcional): propiedad completa mediante la vía que el spike demuestre viable. El criterio de aceptación «Puede conectar una cuenta Steam» debe redactarse en función de lo que el spike confirme. Esto pertenece al Documento 03, pero condiciona el onboarding del Documento 04.

### R2 — Los metadatos: las 12 dimensiones no existen en ninguna parte

La sección 5 define una ficha rica (ritmo, complejidad, narrativa 0–5, exploración 0–5…). Ninguna fuente pública ofrece eso. Lo que sí existe, en general, son **géneros, categorías (individual, cooperativo, PvP…), etiquetas de usuario ordenadas por votos, valoraciones y descriptores de contenido**.

**Propuesta (incorporada al Documento 02, §3):** las dimensiones se derivan de las etiquetas mediante una **tabla de correspondencias etiqueta → dimensiones** mantenida por nosotros, versionada y distribuida con la app. Es un archivo de datos, no código. Con unas 100–150 etiquetas bien mapeadas se cubre la mayoría de juegos de Steam. Cada ficha guarda además una **confianza** según cuántas etiquetas reconocidas tiene. Esto resuelve la pregunta 2 de la sección 23 («¿cómo clasificar miles de juegos sin etiquetarlos a mano?»).

### R3 — Tiempo de la primera sincronización

Si los metadatos se obtienen juego a juego de una fuente con límite de peticiones, una biblioteca de 1.000 juegos puede tardar **decenas de minutos** en la primera carga. El onboarding dice «Análisis → Preguntas → Primera recomendación», y eso choca con ese tiempo de espera.

**Propuesta:** carga de metadatos **priorizada y progresiva**: primero instalados, después jugados recientemente y luego el resto. El motor ya puede recomendar con el catálogo parcial (sabe que lo es y lo dice). Las preguntas iniciales del onboarding sirven para cubrir esa espera. El indicador «menos de 10 segundos una vez sincronizado» se mantiene; la primera sincronización tendrá su propio objetivo.

### R4 — En el MVP (solo Steam), el problema real no son los duplicados, sino los «no juegos»

Con un único launcher casi no hay duplicados entre plataformas. Lo que sí aparecerá: bandas sonoras, servidores dedicados, SDK, herramientas, demos, *playtests*, redistribuibles y software (editores, fondos de pantalla).

**Propuesta:** el catálogo clasifica cada entrada con un `tipo` (juego, demo, herramienta, software, banda sonora, desconocido) y **solo los juegos son candidatos**. Hay que añadirlo como criterio de aceptación: «Ninguna recomendación es un elemento que no sea un juego». La fusión de duplicados entre launchers sigue siendo necesaria, pero pasa a ser prioritaria en la V1.1.

---

## B. Incoherencias internas del documento

### I1 — El 20 % de la puntuación no existe en el MVP

La sección 6.2 asigna 20 puntos al contexto y aclara que en modo normal se usa «un perfil neutral». Pero Mood Gaming es de la segunda fase, así que en la versión 1.0 **todos los juegos recibirían la misma nota en ese factor**. El ranking no cambia, pero las puntuaciones mostradas quedan comprimidas y la tabla de pesos engaña.

**Propuesta (incorporada):** los pesos de los factores inactivos **se redistribuyen proporcionalmente** entre los activos. Sin contexto, la afinidad pesa 37,5 en lugar de 30, etc.

### I2 — «91/100» y «94 %» contradicen la honestidad que el propio documento exige

La sección 6.5 dice que la puntuación «no es una predicción de éxito garantizado», pero un número de dos cifras se lee exactamente así. Además, el valor absoluto no significa nada estable: depende del tamaño de la biblioteca, de la confianza del perfil y de los pesos.

**Propuesta:** en las tarjetas, **etiqueta cualitativa** («Muy buena coincidencia», «Buena coincidencia», «Exploratoria») junto a los motivos. El número queda en «Ver detalles» con el desglose por factor. Es una decisión de UX (Documento 04), pero el motor ya produce ambas cosas.

### I3 — «Descartar» y la lista de feedback se solapan

En el modo 01, «Descartar» es una acción, y en la sección 6.6 hay seis respuestas, varias de ellas descartes con matices distintos. Si el usuario pulsa «Descartar» sin decir por qué, el motor no sabe si debe aprender algo o no, que es justo el matiz que la sección 6.6 considera esencial.

**Propuesta (incorporada):** «Descartar» abre un menú de un toque con los motivos: *Hoy no me apetece · No me interesa · Ya lo he jugado · Lo probé y no me gustó*. Elegir un motivo es opcional; si no se elige ninguno, se trata como «hoy no» (efecto mínimo, sin aprendizaje permanente).

### I4 — «¡Me gusta!» es ambiguo

¿Me gusta **el juego** (que quizá no he jugado) o **la recomendación**? Si el juego no se ha jugado, no puede ser una evidencia de disfrute.

**Propuesta (incorporada):** si el juego no se ha jugado, el botón dice «Buena idea» y cuenta como **interés** (señal débil y además lo guarda para después). Si se ha jugado, dice «Me gusta» y cuenta como **opinión** (señal fuerte).

### I5 — «Registro de horas disponibles» (Nivel A)

Puede significar *horas jugadas* o *tiempo disponible para jugar*. Lo segundo es contexto, que es de Mood (fase 2).

**Propuesta:** redactarlo como «Registro de horas jugadas». Si la intención era el tiempo disponible, que pase al nivel B junto con Mood.

### I6 — «Pendiente de clasificación» frente a «evitar recomendaciones no deseadas»

La sección 8 dice que un juego dudoso no se bloquea en silencio, sino que se marca como pendiente. Pero si sigue siendo candidato, puede recomendarse justo el juego que se quería evitar.

**Propuesta (incorporada):** un juego pendiente de clasificación de contenido **no es candidato**, pero **sí es visible** en la Biblioteca con un aviso y un botón de revisión. Así no se bloquea en silencio (el usuario lo ve y decide) y tampoco se recomienda por error.

### I7 — Penalizar lo «jugado hace pocas horas» puede ser contraproducente

Si ayer jugaste dos horas a un juego que te está encantando, «sigue con él» es una respuesta perfectamente válida a «¿a qué juego hoy?».

**Propuesta (incorporada):** penalización suave y configurable. Además, el motor puede presentar una recomendación como **«Continuar»** cuando el juego tiene una racha de sesiones reciente con buena evidencia, sin que ocupe el hueco de descubrimiento.

### I8 — Juegos completados

El documento distingue el estado «Completado», pero el motor no dice qué hacer con él. ¿Se recomienda The Witcher 3 si ya lo terminaste?

**Propuesta (incorporada):** se introduce la **rejugabilidad** (derivada de etiquetas: roguelike, sandbox, multijugador, simulación… frente a narrativo lineal). Un juego completado y poco rejugable recibe una penalización fuerte; uno rejugable, apenas ninguna. El usuario puede marcar cualquier juego como «No volver a recomendar» o «Me apetece rejugarlo». Esto responde a la pregunta 6 de la sección 23.

---

## C. Huecos que conviene cubrir

### H1 — La señal de calidad más valiosa no está en el documento

La sección 23 pregunta cómo evaluar sin depender solo de valoraciones. La respuesta ya está en los datos: **cuando el usuario pulsa «Lo he elegido», en la siguiente sincronización podemos ver cuántas horas ha jugado realmente a ese juego.** Si a los 7 días ha jugado más de una hora, la recomendación funcionó; si ha jugado 10 minutos, no. Es una métrica objetiva, local y sin preguntas.

**Propuesta (incorporada al Documento 02, §11):** este es el indicador principal de calidad del recomendador. Se calcula y se guarda en local, sin telemetría.

### H2 — El arranque en frío necesita un diseño concreto

«Preguntas iniciales sobre preferencias» es vago. La señal más barata y fuerte que existe es **pedir al usuario que marque, de su propia biblioteca, 3–5 juegos favoritos y 1–3 que no le gustaron**. Eso aporta más que cualquier cuestionario genérico y tarda unos 30 segundos.

**Propuesta (incorporada):** onboarding = selección de favoritos y no deseados de su biblioteca, ordenada por horas jugadas, más 2–3 preferencias opcionales («No me gustan los juegos por turnos»…).

### H3 — Juegos de una misma saga

Recomendar Dark Souls II y Dark Souls III en la misma tanda pasa el filtro de duplicados pero falla el de diversidad. Y recomendar la secuela de un juego que no has jugado tampoco tiene mucho sentido.

**Propuesta:** el catálogo intenta detectar la **franquicia** (si la fuente de metadatos la ofrece; si no, mediante una heurística por título). Dos juegos de la misma franquicia se consideran casi idénticos a efectos de diversidad. La lógica de secuelas queda en el registro de ideas (no es MVP).

### H4 — Multijugador sin servidores / solo online

Un juego cuyo modo principal es online puede no ser jugable a solas o haber cerrado sus servidores. **Propuesta:** el aviso «Qué debes saber» incluye «Principalmente multijugador online». No se excluye (no podemos saberlo con fiabilidad).

---

## D. Cosas que están bien y no tocaría

- **Motor determinista y explicable, sin LLM.** Es la decisión correcta. Además, hace el sistema testeable, que es lo que permite el criterio «poder justificar cada resultado».
- **La opinión explícita pesa más que las horas.** Correcto y fundamental (el ejemplo de las 100 horas con amigos está muy bien elegido).
- **«Hoy no me apetece» no toca el perfil.** Es el matiz más importante de toda la sección de feedback.
- **La ruleta usa candidatos filtrados, con azar real dentro del grupo.** Correcto.
- **El estado de ánimo no sustituye al perfil.** Correcto, y el Documento 02 lo formaliza como capas separadas.
- **Sin servicio residente ni telemetría.** Correcto, y además simplifica mucho la ingeniería.

---

## E. Cambios propuestos a los criterios de aceptación del MVP (§18.1)

Añadir:

- Ninguna recomendación es una herramienta, banda sonora, demo o software.
- Ningún juego pendiente de clasificación de contenido aparece como candidato.
- El motor puede recomendar con el catálogo parcial durante la primera sincronización e indica que lo es.
- Con la misma entrada, el motor produce siempre la misma salida (determinismo comprobable).
- Las explicaciones solo citan factores que han contribuido realmente a la puntuación.
- Se registra localmente el resultado de cada «Lo he elegido» (horas jugadas a los 7 días).

Reformular:

- «Puede conectar una cuenta Steam» → en función del resultado del spike (R1).
- «Registro de horas disponibles» → «Registro de horas jugadas» (I5).

---

## F. Orden de trabajo propuesto

1. ✅ Documento 01 — Product Definition (tuyo).
2. ✅ Esta revisión.
3. ✅ **Documento 02 — Recommendation Engine** (entregado junto a esta revisión), con prototipo de referencia ejecutable y tests.
4. ✅ **Spike técnico Steam** (hecho el 22 y 26-11): leer una biblioteca de prueba local, obtener metadatos de una muestra y medir la cobertura de etiquetas, tiempos y límites de peticiones. Con esos resultados se recalibró la tabla etiqueta → dimensiones del Documento 02.
5. Documento 03 — Game Database & Integrations (con los resultados del spike).
6. Documento 04 — UX/UI.
7. Documento 05 — Technical Implementation.

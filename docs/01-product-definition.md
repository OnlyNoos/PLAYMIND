# **PLAYMIND — Documento de definición del producto**

VERSIÓN 1.0 · DEFINICIÓN FUNCIONAL Y ALCANCE DEL PROYECTO

Voy a plantearlo como si fuéramos a desarrollar un producto comercial de verdad, no simplemente un experimento que empieza con una idea interesante y termina acumulando funcionalidades hasta que nunca se publica.

Y quiero establecer una regla desde el principio:

**PLAYMIND no tiene que ser el programa de videojuegos más completo del mundo. Tiene que ser el programa que mejor resuelve el problema de decidir a qué jugar.**

Esta distinción va a condicionar absolutamente todas las decisiones de diseño.

Voy a definirlo con mentalidad de producto, diseño de sistemas y desarrollo de software. Incluyendo lo que hace, lo que no hace, cómo funciona internamente, qué datos necesita, cómo toma decisiones, qué tecnologías utiliza y, especialmente, cuándo consideraremos que está terminado.

# **1. Identidad y definición del producto**

# **PLAYMIND**

## Your games. Your mood. Your next adventure.

Windows desktop

Local-first

Lightweight

Gaming intelligence

**Definición:**

PLAYMIND es una aplicación de escritorio ligera que analiza las bibliotecas de videojuegos de un usuario, aprende de sus preferencias y hábitos de juego y recomienda experiencias concretas en función de sus gustos, su disponibilidad y su estado de ánimo.

Su objetivo es reducir la indecisión y facilitar el descubrimiento de videojuegos que el usuario ya posee, pero que posiblemente no recordaba, no había considerado o no sabía que podían gustarle.

No vende videojuegos, no distribuye juegos, no sustituye a los launchers y no pretende convertirse en una red social.

Es una herramienta de decisión.

## **El problema que resuelve**

Hay un comportamiento muy habitual entre los jugadores:

1. Abren Steam.
2. Recorren su biblioteca.
3. No saben qué jugar.
4. Abren Epic.
5. Tampoco saben qué jugar.
6. Terminan jugando a lo mismo de siempre o cerrando el ordenador.

Esto sucede incluso teniendo cientos de juegos.

El problema no es la falta de videojuegos. Es la falta de un mecanismo que conecte correctamente lo que una persona tiene, lo que le gusta y lo que le apetece jugar en ese momento.

PLAYMIND debe resolver precisamente esa desconexión.

## **Público objetivo**

No vamos a intentar satisfacer a todos los públicos desde el primer día.

| Público                                      | Prioridad                 |
| -------------------------------------------- | ------------------------- |
| Jugadores con bibliotecas grandes            | Principal                 |
| Jugadores con muchos juegos pendientes       | Principal                 |
| Jugadores indecisos                          | Principal                 |
| Jugadores que quieren descubrir géneros      | Secundario                |
| Streamers y creadores                        | Expansión                 |
| Usuarios que buscan recomendaciones externas | Fuera del alcance inicial |

El usuario ideal tiene bastantes videojuegos repartidos entre diferentes plataformas y necesita ayuda para aprovecharlos.

# **2. Los cinco pilares del producto**

Todo lo que desarrollemos debe encajar en uno de estos pilares.

**01. Conocer tu biblioteca**

Saber qué juegos tienes, dónde están, cuáles están instalados y qué has jugado.

**02. Comprender tus gustos**

Identificar patrones de comportamiento, afinidades y preferencias reales.

**03. Recomendar con criterio**

Seleccionar juegos adecuados, diversos y con una justificación comprensible.

**04. Adaptarse al momento**

Considerar energía, tiempo, ganas de concentrarse y experiencia deseada.

**05. Hacer divertida la decisión**

Mascota, ruleta y participación comunitaria como capas de experiencia.

Una funcionalidad que no contribuya a alguno de estos pilares tendrá que justificar muy bien su existencia.

# **3. Alcance: qué entra y qué no entra**

Esta es probablemente la sección más importante del documento.

Vamos a separar el producto en tres niveles.

**Nivel A — Producto esencial**

Obligatorio

Todo lo necesario para que PLAYMIND cumpla su promesa principal.

- Integración inicial con Steam.
- Detección de juegos instalados.
- Registro de horas disponibles.
- Catálogo unificado.
- Clasificación y etiquetado.
- Perfil de gustos.
- Motor de recomendaciones.
- Tres recomendaciones principales.
- Feedback del usuario.
- Exclusiones y filtros.
- Base de datos local.
- Instalador de Windows.
- Apertura y cierre completos.

  **Nivel B — Experiencia ampliada**

  Después del MVP

  Mejora la experiencia, pero no es necesaria para demostrar que el producto funciona.
- Ruleta de videojuegos.
- Mascota animada.
- Modo Mood Gaming.
- Más launchers.
- Historial de recomendaciones.
- Ajustes avanzados.

  **Nivel C — Expansión**

  Futuro

  Funcionalidades que requieren una evolución del producto.
- Integración Twitch.
- Votaciones de chat.
- Sugerencias de espectadores.
- Overlay OBS.
- Perfiles de streamer.
- Sincronización entre ordenadores.

**Regla de oro:** el nivel B no puede retrasar el lanzamiento del nivel A. El nivel C tampoco puede condicionar la arquitectura del MVP.

Esto significa que no vamos a desarrollar la mascota antes de tener un motor de recomendaciones que funcione.

# **4. Las bibliotecas: cómo conocer los juegos del usuario**

El sistema necesita construir un catálogo único independientemente de dónde proceda cada videojuego.

Pero hay que distinguir varios conceptos que no deben mezclarse.

## **4.1. Los cuatro estados de un videojuego**

Cada título tendrá información sobre su propiedad y disponibilidad.

| Estado       | Significado                             |
| ------------ | --------------------------------------- |
| En propiedad | El usuario tiene acceso al juego        |
| Instalado    | Está físicamente instalado              |
| Jugado       | Existe constancia de que se ha iniciado |
| Completado   | El usuario indica que lo ha terminado   |

Estos estados son independientes.

Por ejemplo, un juego puede estar en propiedad, no instalado, tener 80 horas registradas y estar completado.

No debemos confundir un juego no instalado con un juego nunca jugado.

## **4.2. Plataformas compatibles**

Definiría esta hoja de ruta:

| Plataforma      | Integración                         | Versión |
| --------------- | ----------------------------------- | ------- |
| Steam           | API y datos locales                 | MVP     |
| Epic Games      | Datos locales disponibles           | V1.1    |
| GOG Galaxy      | Integración local                   | V1.1    |
| Ubisoft Connect | Datos locales                       | V1.2    |
| EA App          | Datos locales                       | V1.2    |
| Xbox PC         | Datos accesibles                    | V1.2    |
| Riot Games      | Detección local y datos disponibles | V1.2    |
| Battle.net      | Detección local                     | V1.2    |
| Amazon Games    | Detección local                     | V1.3    |
| itch.io         | Integración disponible              | V1.3    |

No significa que todas tengan idéntica profundidad de integración.

Cada conector debe declarar qué información puede obtener:

- Inventario.
- Identificador del juego.
- Horas jugadas.
- Última ejecución.
- Instalación.
- Ruta ejecutable.
- Capacidad de lanzamiento.

Si una plataforma no ofrece un dato, se muestra como desconocido. No se inventa.

## **4.3. Duplicados**

Un mismo juego puede aparecer en tres launchers diferentes.

PLAYMIND debe reconocerlo como un único videojuego con varias fuentes de acceso.

Ejemplo:

**The Witcher 3: Wild Hunt**

Juego unificado

Tres registros de plataforma asociados

Steam

Propiedad · Instalado

GOG

Propiedad · No instalado

Epic

No registrado

El identificador principal será el del catálogo interno de PLAYMIND. Los identificadores de Steam, GOG y demás plataformas se guardarán como identificadores externos.

Esto evita recomendar tres veces el mismo título.

## **4.4. Sincronización**

No quiero que el programa escanee el disco duro entero cada vez que se abre.

Funcionamiento propuesto:

1. Primera ejecución: análisis inicial.
2. Siguientes ejecuciones: comprobación de cambios.
3. Detección de nuevas instalaciones.
4. Actualización de estadísticas cuando estén disponibles.
5. Actualización manual mediante un botón.

La aplicación no necesita vigilar permanentemente el ordenador.

La sincronización debe ser incremental y tener un límite razonable de tiempo.

# **5. El catálogo inteligente de videojuegos**

Esta parte es fundamental y posiblemente la que más influirá en la calidad de las recomendaciones.

Los datos de los launchers no son suficientes.

Necesitamos conocer qué tipo de juego es cada título.

Para ello, cada videojuego tendrá una ficha interna.

## **5.1. Información de cada juego**

| Campo                      | Ejemplo                   |
| -------------------------- | ------------------------- |
| Nombre                     | Valheim                   |
| Géneros                    | Supervivencia, aventura   |
| Subgéneros                 | Sandbox, construcción     |
| Temática                   | Fantasía, vikingos        |
| Cámara                     | Primera / tercera persona |
| Modo                       | Individual / cooperativo  |
| Ritmo                      | Variable                  |
| Complejidad                | Media                     |
| Dificultad                 | Media                     |
| Narrativa                  | Baja                      |
| Exploración                | Alta                      |
| Construcción               | Alta                      |
| Combate                    | Media                     |
| Progresión                 | Alta                      |
| Duración                   | Variable                  |
| Clasificación de contenido | Etiquetas específicas     |

No todos estos datos tienen que proceder del usuario.

El catálogo tendrá información precargada y posteriormente el sistema podrá ajustarla mediante las interacciones.

## **5.2. Etiquetado multidimensional**

No quiero que el sistema se limite a clasificar los juegos como RPG, shooter o estrategia.

Dos RPG pueden ofrecer experiencias completamente distintas.

Por eso utilizaremos dimensiones independientes:

- Exploración.
- Combate.
- Construcción.
- Gestión.
- Narrativa.
- Supervivencia.
- Resolución de problemas.
- Competitividad.
- Cooperación.
- Creatividad.
- Progresión.
- Relajación.

Cada dimensión tendrá una intensidad de 0 a 5.

Así podemos detectar relaciones entre videojuegos que aparentemente no tienen mucho en común.

Por ejemplo, dos juegos pueden ser de géneros distintos, pero compartir una combinación muy atractiva para un jugador: progresión constante, exploración y construcción.

## **5.3. De dónde salen los datos**

Para no convertir la aplicación en un proyecto de introducción manual de miles de videojuegos:

1. Utilizaremos metadatos de fuentes externas con condiciones de uso compatibles.
2. Guardaremos los metadatos en caché.
3. Reutilizaremos información de juegos ya catalogados.
4. Permitiremos corregir datos incorrectos.
5. Utilizaremos una clasificación automática solo cuando falte información.

No necesitamos una base de datos mundial perfecta para lanzar el producto.

Necesitamos información suficientemente buena sobre los juegos que tiene el usuario.

# **6. El motor de recomendaciones**

Esta es la pieza central de PLAYMIND.

Debe ser un sistema determinista, explicable y mejorable.

No quiero que una IA generativa se invente que un juego le va a gustar a alguien porque comparte tres palabras con otro título.

## **6.1. Construcción del perfil del jugador**

El perfil se construye a partir de cuatro fuentes:

**A. Comportamiento**

- Horas jugadas.
- Frecuencia de sesiones.
- Recencia.
- Repetición.
- Abandono.

**B. Características de los juegos**

- Géneros.
- Mecánicas.
- Ritmo.
- Complejidad.
- Temática.

**C. Opinión del usuario**

- Juegos favoritos.
- Juegos que no le gustan.
- Juegos terminados.
- Juegos abandonados voluntariamente.

**D. Contexto de decisión**

- Tiempo disponible.
- Estado de ánimo.
- Energía.
- Experiencia deseada.

La opinión explícita del usuario siempre tendrá más importancia que una inferencia basada exclusivamente en horas.

Por ejemplo, jugar 100 horas a un juego no demuestra necesariamente que sea tu favorito. Quizá simplemente lo utilizas con amigos.

## **6.2. Las puntuaciones**

Cada juego candidato recibirá una puntuación de afinidad.

Propongo empezar con esta distribución:

| Factor                 | Peso    |
| ---------------------- | ------- |
| Afinidad con gustos    | 30      |
| Evidencia de disfrute  | 20      |
| Adecuación al contexto | 20      |
| Descubrimiento         | 15      |
| Disponibilidad         | 10      |
| Variedad               | 5       |
| **Total**              | **100** |

Hay que precisar una cosa: la puntuación del contexto solo tendrá peso cuando exista información contextual, como en Mood Gaming. En el modo normal utilizaremos un perfil neutral, sin inventar estados de ánimo.

## **6.3. Penalizaciones**

Antes de generar recomendaciones, el sistema debe descartar:

- Juegos bloqueados por el usuario.
- Juegos que no cumplen los filtros de contenido.
- Juegos que el usuario ya ha marcado como no deseados.
- Juegos duplicados.
- Juegos no disponibles en la biblioteca.
- Juegos que no pueden verificarse como accesibles, cuando se exija acceso comprobado.

Además, puede aplicar penalizaciones configurables:

- Jugado hace pocas horas.
- Recomendado recientemente.
- Rechazado varias veces.
- Demasiado parecido a otro candidato seleccionado.

No eliminaría automáticamente juegos por llevar mucho tiempo sin jugar.

Eso sería contraproducente: precisamente queremos recuperar juegos olvidados.

## **6.4. Diversidad de resultados**

El sistema no debe devolver tres juegos de supervivencia porque sean los que más puntos tienen.

Seleccionará el primero por puntuación y después evaluará los siguientes considerando también la similitud entre candidatos.

La selección final buscará:

1. Una recomendación de alta afinidad.
2. Una alternativa diferente que también encaje.
3. Una propuesta de descubrimiento.

Esto evita resultados repetitivos.

## **6.5. Explicaciones**

Cada recomendación mostrará tres elementos:

- Por qué encaja contigo.
- Qué tiene de interesante ahora.
- Qué debes saber antes de jugar.

Ejemplo ficticio:

**Subnautica**

Alta afinidad

# **91/100**

Ejemplo ilustrativo

**¿Por qué te lo recomendamos?**

- Te gustan las experiencias de exploración.
- Disfrutas de la progresión y la construcción.
- No lo has jugado anteriormente.
- Encaja con una sesión individual de descubrimiento.

No es una predicción de éxito garantizado, sino una explicación de los factores que han intervenido en la selección.

## **6.6. Aprendizaje mediante feedback**

Después de cada recomendación tendremos unas respuestas sencillas:

- ¡Me gusta!
- Ya lo he jugado.
- No me interesa.
- No me apetece hoy.
- Ya lo he probado y no me gustó.
- Lo he elegido.

Estas respuestas no significan lo mismo.

Por ejemplo, «no me apetece hoy» no debe reducir la afinidad permanente con ese videojuego.

En cambio, «no me gustó» sí debe modificar el perfil.

Este matiz es esencial para que el motor aprenda correctamente.

# **7. Los tres modos, definidos funcionalmente**

Ahora vamos a cerrar el funcionamiento de cada modalidad para que no se solapen.

## **Modo 01 — DECIDE FOR ME**

Incluido en el MVP

Es la pantalla principal y la funcionalidad que debe estar más pulida.

Funcionamiento:

1. El usuario abre PLAYMIND.
2. Se comprueba si hay cambios en la biblioteca.
3. Se obtiene el perfil de preferencias.
4. Se ejecuta el motor de recomendaciones.
5. Se muestran tres videojuegos.

Cada resultado muestra:

- Portada.
- Nombre.
- Plataforma.
- Horas jugadas.
- Estado de instalación.
- Puntuación de afinidad.
- Motivos de recomendación.

Acciones disponibles:

- Jugar.
- Ver detalles.
- Otra recomendación.
- Descartar.
- Guardar para después.

**Regla:** una generación produce tres candidatos finales. Si se solicita otra recomendación, se excluyen temporalmente los resultados anteriores para evitar que aparezcan una y otra vez.

## **Modo 02 — ROULETTE**

Segunda fase

Funcionamiento:

1. El motor selecciona entre seis y ocho juegos.
2. Todos deben superar los filtros.
3. Se presentan en una ruleta.
4. El usuario pulsa iniciar.
5. La mascota hace girar la ruleta.
6. El usuario puede ordenar detenerla.
7. El resultado es el juego seleccionado.

Una decisión importante: la ruleta no debe ser una selección completamente aleatoria de toda la biblioteca.

Debe utilizar un conjunto de candidatos filtrados por el motor.

Así no acaba seleccionando un juego que el usuario odia o que no puede jugar.

La aleatoriedad será real dentro del grupo de candidatos, sin manipular el resultado para favorecer artificialmente un título.

## **Modo 03 — MOOD GAMING**

Segunda fase

Funcionamiento:

1. El usuario inicia el modo.
2. Responde a una serie de preguntas.
3. El sistema construye un perfil temporal de la sesión.
4. Combina ese perfil con sus gustos habituales.
5. Presenta una recomendación principal y dos alternativas.

La clave es que el estado de ánimo no sustituye al perfil del jugador.

Si una persona disfruta de los juegos de estrategia, pero hoy está agotada, el programa puede buscar una experiencia estratégica menos exigente.

No tiene que recomendarle un juego de plataformas simplemente porque quiera desconectar.

### **Diseño del cuestionario**

Máximo de siete preguntas, con posibilidad de terminar antes.

Las dimensiones que medirá serán:

| Dimensión     | Qué busca                             |
| ------------- | ------------------------------------- |
| Energía       | Cuánta actividad apetece              |
| Concentración | Cuánto esfuerzo mental se acepta      |
| Ritmo         | Tranquilidad, progresión o acción     |
| Motivación    | Qué tipo de experiencia se desea      |
| Socialización | Individual, cooperativo o competitivo |
| Tiempo        | Duración disponible                   |
| Familiaridad  | Conocido, nuevo o sorpresa            |

Las preguntas serán adaptativas y las respuestas se podrán modificar.

No almacenaremos estados de ánimo como un historial psicológico. El contexto de una sesión será temporal y solo se conservará si el usuario decide guardar su historial de recomendaciones.

# **8. El sistema de contenido y seguridad**

Este apartado necesita reglas precisas para evitar falsos positivos.

La clasificación debe basarse en la naturaleza del videojuego y no en la simple presencia de palabras relacionadas con sexualidad.

## **Clasificación propuesta**

| Tipo de contenido                              | Comportamiento       |
| ---------------------------------------------- | -------------------- |
| Pornografía explícita como finalidad principal | Excluir              |
| Simuladores sexuales explícitos                | Excluir              |
| Desnudos ocasionales                           | Permitir             |
| Romance y relaciones                           | Permitir             |
| Contenido erótico secundario                   | Permitir             |
| Violencia y gore                               | Permitir por defecto |
| Terror                                         | Permitir por defecto |
| Drogas y temáticas adultas                     | Permitir por defecto |

Además, habrá tres mecanismos:

**1. Filtro automático**

Una lista de títulos y categorías que deben excluirse.

**2. Lista personal**

El usuario puede bloquear juegos independientemente de su clasificación.

**3. Revisión de casos dudosos**

Cuando la clasificación no sea fiable, el juego no se bloqueará silenciosamente: se marcará como pendiente de clasificación y se ofrecerá una forma de revisarlo.

La prioridad será evitar recomendaciones no deseadas sin censurar videojuegos convencionales por contener elementos adultos.

# **9. Mascota y experiencia visual**

La mascota es importante para diferenciar el producto, pero no debe convertirse en un proyecto de animación independiente.

Mi propuesta es un cuervo.

Tiene sentido con una identidad oscura, curiosa y ligeramente gamberra.

Podría llamarse provisionalmente **MINDY**, aunque no cerraría el nombre todavía.

9

## **Personalidad**

- Curioso.
- Inteligente.
- Un poco sarcástico.
- Entusiasta de los videojuegos.
- No demasiado infantil.

## **Animaciones necesarias**

Solo cinco en la primera implementación de la mascota:

1. Idle: espera.
2. Thinking: análisis.
3. Happy: recomendación encontrada.
4. Spin: ruleta.
5. Reaction: selección o descarte.

Nada de construir un sistema de inteligencia artificial conversacional para la mascota.

Su personalidad se expresa mediante animaciones, frases predefinidas y reacciones contextuales.

## **Interfaz general**

La aplicación tendrá una estética oscura y limpia, con acentos violetas.

Tres principios:

- Información clara.
- Pocas opciones visibles simultáneamente.
- Nada de paneles llenos de estadísticas innecesarias.

No queremos que abrir PLAYMIND sea como abrir un gestor de bibliotecas.

Queremos que en pocos segundos estés viendo qué jugar.

# **10. La versión streamer: especificación independiente**

La integración con Twitch merece su propio módulo, pero no debe introducir dependencias en el funcionamiento normal.

## **Funciones**

| Función     | Descripción                        |
| ----------- | ---------------------------------- |
| Votación    | Chat vota entre candidatos         |
| Sugerencias | Chat propone juegos                |
| Ruleta      | Selección comunitaria              |
| Retos       | Chat elige juegos pendientes       |
| Overlay     | Mostrar candidatos en directo      |
| Moderación  | Control de propuestas y votaciones |

## **Reglas de funcionamiento**

- El streamer siempre controla qué juegos pueden aparecer.
- El chat no puede introducir ejecutables ni rutas.
- Las sugerencias se comparan con la biblioteca local.
- Los títulos bloqueados nunca se muestran.
- Se limita la frecuencia de mensajes.
- Los moderadores pueden intervenir.
- La desconexión de Twitch no afecta al programa principal.

La conexión será opcional y se autorizará mediante el sistema oficial de Twitch.

El módulo no se ejecutará cuando no se utilice.

# **11. Arquitectura técnica definitiva**

Quiero cerrar una arquitectura suficientemente flexible, pero sin sobredimensionarla.

## **Arquitectura de PLAYMIND**

**Frontend**

Tauri + React + TypeScript

Interfaz, navegación y componentes visuales

**Core**

Rust

Sincronización, catálogo, filtros y recomendaciones

**SQLite**

Datos locales

**Conectores**

Launchers y Twitch

## **Decisiones técnicas**

| Elemento                  | Decisión                    |
| ------------------------- | --------------------------- |
| Sistema operativo inicial | Windows 10/11               |
| Framework                 | Tauri 2                     |
| Interfaz                  | React + TypeScript          |
| Backend                   | Rust                        |
| Base de datos             | SQLite                      |
| Comunicación              | Comandos internos de Tauri  |
| Imágenes                  | Caché local limitada        |
| Sincronización            | Bajo demanda                |
| Instalación               | Instalador Windows          |
| Actualizaciones           | Manuales en primera versión |

## **Estructura de módulos**

El código se dividirá en módulos independientes:

```
playmind/
│
├── app/
│   ├── interface/
│   └── components/
│
├── core/
│   ├── library/
│   ├── connectors/
│   ├── metadata/
│   ├── profiles/
│   ├── recommendation/
│   ├── filters/
│   └── feedback/
│
├── database/
│   ├── schema/
│   └── migrations/
│
├── assets/
│   ├── mascot/
│   └── icons/
│
├── integrations/
│   └── twitch/
│
└── tests/
```

La separación es importante: podremos incorporar un launcher nuevo sin reescribir el motor de recomendaciones.

## **Base de datos**

Como mínimo, tendremos estas entidades:

| Tabla            | Contenido                                 |
| ---------------- | ----------------------------------------- |
| games            | Catálogo de videojuegos                   |
| sources          | Plataformas y launchers                   |
| ownership        | Propiedad y procedencia                   |
| installations    | Estado y ubicación de instalación         |
| play_stats       | Horas y estadísticas                      |
| game_tags        | Géneros y características                 |
| user_preferences | Gustos del usuario                        |
| exclusions       | Bloqueos y filtros                        |
| recommendations  | Resultados generados                      |
| feedback         | Respuestas del usuario                    |
| sessions         | Contexto de las sesiones de recomendación |

No necesitamos una base de datos remota.

Todo lo anterior puede funcionar localmente.

# **12. Rendimiento y consumo de recursos**

Este punto no es negociable: PLAYMIND tiene que sentirse ligero.

No tiene sentido crear una aplicación para reducir la indecisión y acabar consumiendo recursos permanentemente.

## **Comportamiento esperado**

| Situación          | Comportamiento           |
| ------------------ | ------------------------ |
| Aplicación cerrada | Sin procesos propios     |
| Aplicación abierta | Interfaz y motor local   |
| Sincronización     | Trabajo puntual          |
| Análisis           | Ejecución bajo demanda   |
| Ruleta             | Solo interfaz            |
| Twitch             | Solo cuando se activa    |
| Caché              | Limitada y administrable |

No prometería todavía un tamaño de instalador concreto ni un consumo de RAM exacto: dependerán de las dependencias, la interfaz y la caché.

Pero sí establecería objetivos de calidad:

- Ningún proceso residente obligatorio.
- Ningún servicio de Windows instalado.
- Ninguna conexión permanente a servidores.
- Ningún escaneo completo del disco en cada apertura.
- Ninguna descarga de metadatos innecesaria.
- Ningún modelo de IA ejecutándose en segundo plano.

La aplicación puede ser pequeña sin sacrificar las funciones esenciales.

# **13. Privacidad y propiedad de los datos**

La biblioteca de una persona, sus horas jugadas y sus hábitos son información que debemos tratar con cuidado.

PLAYMIND seguirá una filosofía local-first.

Esto implica:

- No enviar bibliotecas a un servidor externo.
- No compartir estadísticas con terceros.
- No exigir una cuenta de PLAYMIND.
- No utilizar telemetría obligatoria.
- Permitir borrar todos los datos locales.
- Permitir exportar e importar el perfil.
- Guardar las credenciales de integraciones de manera segura.
- Utilizar las APIs respetando sus condiciones y permisos.

En particular, las claves de Twitch no deben guardarse como texto plano.

La aplicación tampoco debe solicitar contraseñas de Steam, Epic o cualquier otro launcher.

# **14. Diseño de navegación y pantallas**

No quiero más de cinco secciones principales.

La navegación tiene que ser prácticamente inmediata.

**PLAYMIND**

TU PRÓXIMA AVENTURA

# **¿A qué jugamos hoy?**

Hemos analizado tu biblioteca y encontrado tres candidatos.

Hades

94%

DREDGE

88%

Outer Wilds

85%

**Descubrir mis recomendaciones**

Decidir

Ruleta

Mood

Biblioteca

Boceto conceptual de la pantalla principal. Los juegos y puntuaciones son ficticios.

## **Las cinco secciones**

| Sección    | Función                            |
| ---------- | ---------------------------------- |
| Inicio     | Tres recomendaciones principales   |
| Ruleta     | Selección aleatoria inteligente    |
| Mood       | Recomendación según el momento     |
| Biblioteca | Consultar juegos y su estado       |
| Ajustes    | Conectores, preferencias y filtros |

La sección de Twitch aparecerá únicamente cuando se habilite el modo streamer.

La biblioteca no debe convertirse en un segundo Steam. Su función es permitir consultar, buscar, corregir y excluir juegos.

## **Primer inicio de la aplicación**

El onboarding será corto:

1. Bienvenida y explicación de PLAYMIND.
2. Conexión con Steam.
3. Análisis de la biblioteca.
4. Preguntas iniciales sobre preferencias.
5. Primera recomendación.

La aplicación no debe exigir que el usuario complete un cuestionario enorme antes de utilizarla.

Puede empezar con un perfil provisional y mejorar con el uso.

# **15. Sistema de aprendizaje y evolución del perfil**

Quiero dedicarle un apartado propio porque aquí está la diferencia entre un recomendador estático y uno que realmente mejora.

El perfil del usuario tendrá tres capas.

**Capa 1 — Preferencias estables**

Qué géneros, mecánicas y experiencias suelen gustarle.

**Capa 2 — Comportamiento observado**

Qué juega realmente, qué repite, qué termina y qué abandona.

**Capa 3 — Contexto temporal**

Qué le apetece en la sesión actual: acción, tranquilidad, exploración, etc.

Estas tres capas no deben mezclarse.

Un jugador puede ser aficionado a los juegos competitivos y hoy querer una experiencia narrativa tranquila.

El perfil estable sigue siendo el mismo. Lo que cambia es el contexto.

## **¿Cómo aprende sin molestar?**

No quiero ventanas emergentes constantes ni encuestas después de cada partida.

El feedback será voluntario y breve.

También se podrán establecer preferencias permanentes:

- Me encantan los juegos de gestión.
- No me gustan los juegos por turnos.
- Prefiero experiencias individuales.
- No me gustan los juegos excesivamente difíciles.

El sistema podrá sugerir actualizar el perfil cuando detecte contradicciones, pero nunca lo hará automáticamente sin control del usuario.

## **¿Qué ocurre si faltan datos?**

El programa debe reconocer su incertidumbre.

Ejemplo:

«Todavía no tenemos suficiente información sobre tus preferencias de juegos narrativos».

En lugar de inventarse un perfil, podrá hacer una recomendación exploratoria y utilizar el resultado para aprender.

# **16. Casos especiales y errores que debemos prever**

Un producto bien definido también establece qué sucede cuando las cosas no funcionan como esperamos.

| Situación                 | Respuesta de PLAYMIND                            |
| ------------------------- | ------------------------------------------------ |
| Steam no responde         | Utiliza la última biblioteca guardada            |
| Cuenta privada            | Solicita los permisos necesarios                 |
| Juego sin metadatos       | Lo registra como pendiente de clasificar         |
| Juego duplicado           | Fusiona los registros                            |
| Horas desconocidas        | No las interpreta como cero                      |
| Instalación no localizada | Muestra estado desconocido                       |
| Launcher desinstalado     | Conserva el registro histórico                   |
| Juego eliminado           | Permite actualizar la propiedad                  |
| Recomendación repetida    | Aplica control de repetición                     |
| Sin candidatos válidos    | Explica por qué no puede recomendar              |
| Juego bloqueado           | Nunca aparece como candidato                     |
| Cierre inesperado         | Recupera los datos de la última operación segura |

También hay una cuestión importante: algunos juegos pueden estar instalados fuera de los directorios habituales.

La detección de instalaciones tendrá que ser conservadora. No vamos a buscar indiscriminadamente por todas las unidades ni a exigir permisos de administrador.

# **17. Qué NO vamos a desarrollar**

Este apartado es nuestro mecanismo de defensa contra el crecimiento descontrolado.

Voy a ser bastante estricto.

| Funcionalidad                         | Decisión        |
| ------------------------------------- | --------------- |
| Launcher propio                       | No              |
| Descarga de videojuegos               | No              |
| Tienda integrada                      | No              |
| Gestión de actualizaciones de juegos  | No              |
| Sistema de amigos                     | No              |
| Red social                            | No              |
| Chat entre usuarios                   | No              |
| Perfiles públicos                     | No              |
| Sistema de logros propio              | No              |
| Estadísticas competitivas             | No              |
| IA conversacional generalista         | No              |
| Sincronización en la nube             | No en el MVP    |
| Aplicación móvil                      | No              |
| Versión macOS/Linux                   | No inicialmente |
| Sistema de plugins públicos           | No              |
| Editor avanzado de reglas             | No              |
| Motor de recomendaciones mediante LLM | No en el MVP    |

Esto no significa que nunca puedan existir.

Significa que no forman parte de la definición del producto que vamos a construir ahora.

**Si una característica no mejora directamente la elección de un videojuego, no entra en el desarrollo inicial.**

# **18. Plan de desarrollo y condiciones para darlo por terminado**

Aquí es donde vamos a evitar que PLAYMIND se convierta en una obra interminable.

No vamos a medir el progreso por la cantidad de pantallas, botones o líneas de código.

Vamos a medirlo por funcionalidades verificables.

## **Hoja de ruta de desarrollo**

1. **Fase 0 — Fundamentos**

   Definición
   - Arquitectura cerrada.
   - Modelo de datos.
   - Reglas del motor.
   - Alcance del MVP.
   - Diseño funcional.
2. **Fase 1 — Biblioteca**
   - Conexión Steam.
   - Obtención del inventario.
   - Estadísticas.
   - Instalaciones.
   - Catálogo y duplicados.

   **Finalizada cuando:** PLAYMIND conoce correctamente la biblioteca de prueba.
3. **Fase 2 — Inteligencia**
   - Etiquetado.
   - Perfil del jugador.
   - Puntuación.
   - Filtros.
   - Diversidad.
   - Explicaciones.

   **Finalizada cuando:** genera recomendaciones coherentes y justificadas.
4. **Fase 3 — Producto funcional**
   - Interfaz definitiva del MVP.
   - Feedback.
   - Ajustes.
   - Persistencia.
   - Apertura de juegos.
   - Pruebas de errores.

   **Finalizada cuando:** se puede utilizar diariamente sin depender del entorno de desarrollo.
5. **Fase 4 — Lanzamiento MVP**
   - Instalador.
   - Pruebas en Windows limpio.
   - Optimización.
   - Documentación básica.
   - Versión 1.0.

   **Finalizada cuando:** otra persona puede instalarlo y utilizarlo sin nuestra intervención.
6. **Fase 5 — Expansión**
   - Ruleta.
   - Mood Gaming.
   - Mascota.
   - Nuevos launchers.
   - Integración Twitch.

   Cada módulo tendrá sus propios criterios de finalización y no podrá bloquear la versión 1.0.

## **18.1. Criterios de aceptación del MVP**

La versión 1.0 no se considerará terminada hasta cumplir estos requisitos:

- Puede instalarse y desinstalarse correctamente.
- Puede conectar una cuenta Steam.
- Importa la biblioteca disponible.
- Identifica juegos duplicados dentro de los datos conocidos.
- Distingue propiedad, instalación y estadísticas.
- Permite clasificar juegos.
- Permite bloquear títulos.
- Genera tres recomendaciones.
- Las recomendaciones incluyen explicaciones.
- Evita recomendaciones bloqueadas.
- Tiene en cuenta las decisiones del usuario.
- Recuerda los datos entre ejecuciones.
- Puede actualizar la biblioteca manualmente.
- No necesita ejecutarse en segundo plano.
- No necesita una cuenta propia.
- No necesita servicios externos de pago para funcionar.
- No produce errores críticos ante la desconexión de Steam.

## **18.2. Condiciones de parada**

Esta es una parte que quiero dejar especialmente clara.

Cuando se cumplan los criterios anteriores, PLAYMIND 1.0 estará terminado.

No se retrasará porque:

- Queramos otra animación.
- Falte una plataforma.
- Queramos cambiar el diseño de una tarjeta.
- Se nos ocurra otro modo de juego.
- Quede alguna optimización no crítica.

Los errores críticos sí se corrigen. Las mejoras no esenciales pasan a futuras versiones.

# **19. Modelo de negocio y distribución**

No necesitamos decidir ahora cómo monetizarlo, pero sí evitar decisiones técnicas que nos cierren posibilidades.

Mi propuesta inicial:

**PLAYMIND será gratuito en su versión básica.**

El usuario debe poder analizar su biblioteca y recibir recomendaciones sin pagar.

Más adelante podríamos estudiar:

- Una edición gratuita con todas las funciones esenciales.
- Una edición Plus con características avanzadas.
- Funcionalidades específicas para streamers.
- Apoyo voluntario mediante donaciones.

Pero no introduciría publicidad ni suscripciones obligatorias.

Tampoco pondría una función tan esencial como el motor de recomendaciones detrás de un muro de pago.

La distribución inicial sería mediante una web propia y un instalador de Windows firmado cuando sea viable.

# **20. Cómo sabremos si PLAYMIND funciona**

No basta con que el programa abra y muestre tres portadas bonitas.

Necesitamos comprobar que realmente ayuda a elegir.

Establecería estos indicadores:

| Indicador                  | Qué queremos conseguir                        |
| -------------------------- | --------------------------------------------- |
| Tiempo hasta recomendación | Menos de 10 segundos una vez sincronizado     |
| Recomendaciones válidas    | Ninguna incumple filtros o disponibilidad     |
| Diversidad                 | No devolver tres juegos prácticamente iguales |
| Explicabilidad             | Poder justificar cada resultado               |
| Persistencia               | No perder el perfil entre sesiones            |
| Rendimiento                | Sin procesos residentes al cerrar             |
| Fiabilidad                 | Recuperación ante errores de conexión         |

Y haría pruebas con bibliotecas diferentes:

- Una biblioteca pequeña.
- Una biblioteca de varios cientos de juegos.
- Una biblioteca de más de mil juegos.
- Una biblioteca con muchos títulos duplicados.
- Una biblioteca con pocas estadísticas disponibles.

La calidad del recomendador se evaluará también mediante feedback real. No establecería un porcentaje artificial de acierto antes de tener usuarios de prueba.

# **21. Decisiones que dejamos cerradas**

Quiero que este apartado funcione como contrato del proyecto. Si en el futuro tenemos dudas, volvemos aquí.

## **PLAYMIND — Product decisions**

Producto

**Aplicación de escritorio**

Sistema inicial

**Windows 10/11**

Arquitectura

**Tauri + React + Rust**

Almacenamiento

**SQLite local**

Primera integración

**Steam**

Motor inteligente

**Algoritmo propio**

Conexión externa

**No obligatoria**

Publicidad

**No**

Procesos en segundo plano

**No**

**Versión 1.0**

Únicamente biblioteca Steam, análisis, recomendaciones, filtros, feedback e interfaz funcional.

Alcance cerrado

## **22. Registro de ideas futuras**

Para no perder las buenas ideas que surjan durante el desarrollo, tendremos un pequeño registro de funcionalidades pendientes.

No significa que vayamos a desarrollarlas.

| Idea                         | Prioridad futura |
| ---------------------------- | ---------------- |
| Ruleta con mascota           | Alta             |
| Mood Gaming                  | Alta             |
| Epic y GOG                   | Alta             |
| Ubisoft y EA                 | Media            |
| Xbox y Riot                  | Media            |
| Twitch                       | Media            |
| Overlay OBS                  | Media            |
| Mascota personalizable       | Baja             |
| Estadísticas avanzadas       | Baja             |
| Sincronización entre equipos | Baja             |

Toda idea nueva pasa por una pregunta:

**¿Mejora directamente la capacidad de PLAYMIND para recomendar un videojuego o es simplemente algo que estaría bonito tener?**

Si es lo segundo, va al registro.

# **23. Mi recomendación final: no empecemos todavía a programar**

Hay una última cosa que quiero hacer antes de tocar código: definir con precisión el comportamiento del motor de recomendaciones.

Tenemos una arquitectura y un producto definidos, pero todavía hay decisiones que afectan muchísimo a su calidad:

1. Cómo inferir los gustos a partir de las horas sin confundir tiempo jugado con disfrute.
2. Cómo clasificar miles de videojuegos sin etiquetarlos manualmente.
3. Cómo equilibrar recomendaciones seguras con descubrimientos.
4. Cómo medir similitudes entre juegos.
5. Cómo evitar que el algoritmo entre en un bucle recomendando siempre los mismos géneros.
6. Cómo gestionar juegos que el usuario ha jugado, pero no quiere volver a jugar.
7. Cómo evaluar la calidad de los resultados sin depender exclusivamente de las valoraciones del usuario.

Eso merece un diseño técnico específico antes de implementarlo.

## **Orden de trabajo que propongo**

## **Próximos documentos del proyecto**

1. Definido

   **Documento 01 — Product Definition**

   Qué es PLAYMIND, alcance, funcionalidades, arquitectura general y límites.
2. Siguiente

   **Documento 02 — Recommendation Engine**

   Diseño matemático y funcional del motor de recomendaciones, perfiles, etiquetas, puntuaciones, filtros y aprendizaje.
3. Pendiente

**Documento 03 — Game Database & Integrations**

Esquema de datos, catálogo, identificadores, APIs y conectores de plataformas.

1. Pendiente

   **Documento 04 — UX/UI Specification**

   Todas las pantallas, navegación, componentes, estados y comportamiento visual.
2. Pendiente

   **Documento 05 — Technical Implementation**

   Estructura del repositorio, módulos, contratos entre componentes, pruebas y tareas de desarrollo.

**Mi veredicto:** PLAYMIND debe ser un proyecto relativamente pequeño en su primera versión, pero con un núcleo inteligente muy bien diseñado. Prefiero que tengamos cinco funcionalidades que realmente funcionan antes que veinte a medio terminar.

Y hay una ventaja adicional: el primer producto ya será útil por sí mismo. No necesitaremos Twitch, una mascota animada ni seis launchers para que alguien pueda instalarlo, abrirlo y descubrir qué jugar.

El siguiente paso que puedo desarrollar es el documento técnico completo del motor de recomendaciones, incluyendo sus fórmulas, reglas, datos de entrada, pseudocódigo y pruebas para comprobar que recomienda bien. Ese es el corazón de PLAYMIND y donde merece la pena invertir más pensamiento antes de programar.
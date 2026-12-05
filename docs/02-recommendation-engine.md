# PLAYMIND — Documento 02: Recommendation Engine

VERSIÓN 1.4 · 30-11-2026 · Diseño matemático y funcional del motor de recomendaciones

Este documento describe etapas anteriores del motor. El código de la versión 0.8.0 añade afinidad por estilos compartidos, colecciones y referencias jugadas, y es la referencia para el comportamiento actual.

**Cambios en 1.4** (auditoría de repetición con la biblioteca real):
- **Cansancio de exposición** (§5.7): cada vez que ves un juego y no lo eliges suma 1 (0,4 si cambiaste la mano en menos de 2 min; 0,35 si salió en la ruleta) y se olvida con una vida media de 3 días. Penalización: × 0,75^cansancio. Antes solo contaban las manos que duraban más de 60 s y la cuenta se cortaba a los 7 días.
- **Ruleta con azar** (§8.6): las casillas se sortean entre los 40 mejores con probabilidad ∝ exp((S − γ·100·sim)/7). Antes eran siempre las mismas: 5 de cada 9 ruletas seguidas salían idénticas; ahora ninguna (62 juegos distintos en 10 ruletas).
- **Como mucho un favorito por mano** y el hueco de descubrimiento nunca es un juego sobre el que ya hayas opinado: con la «alta baraja» de 1.3, casi toda la mano eran favoritos tuyos.
- **Explicaciones** (§9): tres formulaciones por dimensión, motivos concretos (etiquetas que te tiran, % real de reseñas, horas jugadas y cuánto hace) y ningún motivo repetido entre las cartas de una mano. Si el juego es favorito, la carta lo dice («De tus favoritos»).
- **Descartar** sustituye solo esa carta: las otras dos se quedan (`keep`).
- Resultado en tu biblioteca, 5 días simulados: de 30 a 38 juegos distintos en 45 cartas, y el más repetido baja de 4 a 3 apariciones.

**Cambios en 1.3** (que el motor intuya lo que te puede apetecer, aunque no lo sepas):
- §4.2: **los favoritos son la «alta baraja»**. Favorito jugado: α 1,5 → 2,5. Favorito con menos de 2 h: deja de ser «interés» (+0,3) y pasa a ser `favorite_wish` (s = +0,7, α = 1,2): nadie mete en Favoritos algo que no le tira.
- §5.8 (nuevo): **K — intuición colectiva** con «Más como este» de Steam (filtrado colaborativo: lo que juega la gente a la que le gustan tus favoritos). Capta gustos que las etiquetas no ven. Nueva etiqueta «Corazonada» (§9.5).
- §5.9 (nuevo): **M — momento**: hacia dónde van tus partidas de las dos últimas semanas.
- §7.6 (nuevo): **contexto implícito por la hora**: de madrugada, algo más ligero; en fin de semana, algo largo. Pesa poco (8), no filtra, no penaliza exigencia, se explica y se puede apagar.
- Riot (LoL, TFT, Valorant, LoR, 2XKO) entra en el catálogo con etiquetas curadas y actividad reconstruida de sus registros.

**Cambios en 1.2:** §8.6 Ruleta (modo 02) especificada e implementada y catálogo multiplataforma.

**Cambios en 1.1** (tras ejecutar el motor con una biblioteca Steam de prueba):
- §4.2/§4.4: toda evidencia (también la explícita) se pondera por la confianza de la ficha al construir el perfil. Antes, unos favoritos sin etiquetas volvían negativo todo el perfil.
- §6: nuevo filtro `oculto_en_steam`: los juegos que ocultaste en Steam se tratan como descartados.
- §8.5: «Continuar» deja de ser una decisión abierta y queda especificado.
- §5.2: las reseñas se leen de la página de la tienda (la API `appreviews` dejó de responder JSON).
- §4.5: la afinidad por etiqueta ignora las etiquetas de contenido y de metadatos (`q_ignore` en `tag_map.json`).
- §4.2: un favorito de Steam con menos de 2 h cuenta como interés (s = +0,3), no como favorito.
- §5.4: si Steam no tiene horas registradas para una app (y su configuración local se ha leído), se toma 0 h → N = 1,0.
- §9.2: una frase propia por dimensión (`DIM_REASON`).

Acompañan a este documento:

- `prototype/engine.py`: **especificación ejecutable**. Cada fórmula de este documento está implementada allí con el mismo nombre. Si documento y código discrepan, uno de los dos tiene un bug.
- `prototype/tag_map.json`: tabla inicial etiqueta → dimensiones (§3).
- `prototype/synthetic.py` y `prototype/tests/`: jugadores sintéticos y 42 pruebas del motor y la interfaz (§11, §14). Todas pasan.
- `prototype/cli.py`: el motor usable a diario con tu biblioteca real (salida de `spike/`).
- `prototype/fixtures/`: casos entrada→salida esperada para validar la versión Rust.

El prototipo está en Python solo para iterar rápido sobre el diseño. El producto se implementa en Rust (`core/recommendation`), portando estas funciones una a una y reutilizando los mismos casos de prueba.

---

## 0. Principios

1. **Determinista.** Con la misma entrada, siempre la misma salida. Los empates se resuelven por identificador interno. Sin azar en el modo 01 (la ruleta, en fase 2, introduce azar *después* del motor).
2. **Explicable por construcción.** Cada puntuación es una suma de contribuciones con nombre. Las explicaciones se generan a partir de esas contribuciones, nunca al revés.
3. **Lo explícito manda.** La opinión del usuario sustituye a la inferencia por horas; no se suma a ella.
4. **Desconocido ≠ cero.** Horas, instalación y metadatos ausentes se tratan como desconocidos y tienen su propio comportamiento. Excepción documentada: si la configuración local de Steam se ha leído y no registra horas para una app, se toma 0 h (§5.4), porque Steam solo escribe ese dato al jugar.
5. **Reconoce su incertidumbre.** Cada perfil y cada ficha llevan una confianza. Con poca información, el motor tiende a lo neutral y lo dice.
6. **Todo número es un parámetro.** Pesos, umbrales y penalizaciones viven en un archivo de configuración (§13), no en el código.

---

## 1. Contrato del motor

**Entrada**

| Dato | Origen | Notas |
| --- | --- | --- |
| Lista de juegos | Catálogo (Doc. 03) | Con etiquetas ordenadas, tipo, propiedad, instalación, horas, última ejecución, completado, reseñas, descriptores de contenido |
| Estado del usuario | BD local | Opiniones, preferencias explícitas, reglas de etiquetas, bloqueos, historial de feedback y de recomendaciones |
| Contexto de sesión | Mood (fase 2) | Opcional. Temporal, no se persiste salvo que el usuario guarde historial |
| Configuración | `engine.toml` | §13 |

**Salida**

- De 0 a 3 recomendaciones, cada una con: hueco (`afinidad` | `alternativa` | `descubrimiento`), puntuación total, desglose por factor, etiqueta cualitativa, motivos, «por qué ahora» y avisos.
- Recuento de exclusiones por motivo (para poder explicar un resultado vacío).
- Avisos generales (catálogo parcial, poca información de perfil).

El motor es una **función pura**: no lee ni escribe en la base de datos. El módulo `feedback` es el que persiste los cambios de estado. Esto permite probarlo sin infraestructura.

---

## 2. Visión general del proceso

```
Catálogo ──► §3 Fichas (dimensiones, atributos, modos, confianza, contenido)
                │
Estado ─────► §4 Perfil (línea base μ, afinidad P por dimensión, afinidad Q por etiqueta, confianzas)
                │
                ▼
          §6 Filtros duros ──► recuento de exclusiones
                │
                ▼
          §5 Puntuación (A, D, C, N, V, R, K, M) × penalizaciones
                │
          (§7 Mood: compuerta de afinidad + exceso de exigencia)
                │
                ▼
          §8 Selección de 3 huecos con diversidad
                │
                ▼
          §9 Explicaciones fieles + etiqueta
```

Coste: lineal en el tamaño de la biblioteca, más las similitudes con el historial reciente (unas pocas decenas). En el prototipo Python, una biblioteca de 1.500 juegos se resuelve en menos de 5 s (prueba incluida); en Rust debería quedar muy por debajo de 100 ms.

---

## 3. Representación de cada juego

### 3.1. Vocabulario

**12 dimensiones de experiencia** (qué tipo de disfrute ofrece), en [0, 1] internamente y mostradas de 0 a 5:

`exploración · combate · construcción · gestión · narrativa · supervivencia · puzle · competitividad · cooperación · creatividad · progresión · relajación`

**5 atributos de exigencia** (cuánto pide), en [0, 1]:

`intensidad · complejidad · dificultad · sesión_larga · rejugabilidad`

La separación es deliberada: las **dimensiones** alimentan el gusto (capa estable) y los **atributos** alimentan el encaje con el momento (capa de contexto), los avisos y la penalización de completados. Esto formaliza la idea del Documento 01 de que el estado de ánimo no sustituye al perfil.

**Modos**: `solo`, `coop`, `pvp`, `online`, derivados de etiquetas y categorías.

### 3.2. De etiquetas a dimensiones (noisy-OR)

Ninguna fuente pública da estas dimensiones. Se derivan de las etiquetas de usuario (ordenadas por votos) con una tabla `tag_map.json` en la que cada etiqueta declara cuánto aporta a cada eje, con valores entre −1 y 1.

Peso de una etiqueta según su posición: `w = 1,0` (posiciones 1–5), `0,7` (6–10), `0,4` (11–20), `0` en adelante.

Para cada dimensión k, con las aportaciones positivas `p_t = w_t·m_t,k` y las negativas `n_t = w_t·|m_t,k|`:

```
x_k = [1 − Π(1 − p_t)] · [1 − (1 − Π(1 − n_t))]
```

El noisy-OR satura de forma natural (tres etiquetas de exploración no dan «300 % de exploración»), no depende del orden y es fácil de razonar: «la probabilidad de que el juego tenga esta componente, dado que alguna etiqueta la sugiere».

### 3.3. Atributos (media ponderada)

Los atributos son **niveles**, no presencia, así que se calculan como media ponderada de lo que sugiere cada etiqueta, contraída hacia 0,5:

```
nivel_t = 0,5 + 0,5·m_t,k
a_k = (Σ w_t·nivel_t + 0,5·0,5) / (Σ w_t + 0,5)
```

> **Hallazgo del prototipo.** La primera versión usaba noisy-OR también para los atributos y un *city builder* tranquilo salía «muy complejo» (0,93) porque *Strategy* y *Management* se sumaban. Con la media ponderada queda en 0,61, frente a 0,82 de un *grand strategy*. Esto rompía justo el caso del estratega cansado (§14).

### 3.4. Confianza de la ficha

```
conf_g = min(1, Σ w_t de etiquetas con correspondencia / 4)
```

Cuatro etiquetas principales reconocidas dan confianza plena. Las correcciones manuales del usuario sustituyen el valor calculado y elevan la confianza a ≥ 0,8. Un juego sin etiquetas reconocidas tiene `conf = 0` y queda «pendiente de clasificar» (sigue siendo candidato, con afinidad neutral; ver §5.1).

### 3.5. Similitud entre juegos

```
sim(g, h) = 0,7·cos(x_g, x_h) + 0,3·Jaccard_ponderado(etiquetas_g, etiquetas_h)
sim = 1 si pertenecen a la misma franquicia
```

La franquicia se toma de los metadatos si existen; si no, se aplica una heurística por título («Dark Souls III» → «dark souls»). Responde a la pregunta 4 de la sección 23.

### 3.6. Contenido (§8 del Doc. 01)

| Condición | Resultado |
| --- | --- |
| Descriptor «contenido sexual solo para adultos» o etiqueta *Hentai*/*NSFW* entre las 10 primeras | `exclude` |
| *Sexual Content* o *Nudity* entre las 3 primeras, sin revisión del usuario | `review` (pendiente: no es candidato, pero se ve en la Biblioteca) |
| Cualquier otro caso (incluido *Sexual Content* en posiciones bajas) | `ok` |

Usar la posición de la etiqueta es lo que evita los falsos positivos: un RPG con una escena de sexo tiene esa etiqueta abajo; un juego cuyo propósito es ese la tiene arriba. Los identificadores concretos de los descriptores de Steam deben confirmarse en el spike.

---

## 4. Perfil del jugador

### 4.1. Tres capas, tres representaciones

| Capa | Representación | Cambia con |
| --- | --- | --- |
| 1. Preferencias estables | Ajustes explícitos por dimensión (`E_k`) y reglas por etiqueta (`avoid` / `never`) | Solo el usuario |
| 2. Comportamiento observado | Afinidad por dimensión `P_k`, afinidad por etiqueta `Q_t`, confianzas | Horas, opiniones y feedback |
| 3. Contexto temporal | Vector de sesión (§7) | Cada sesión de Mood; se descarta |

Las capas nunca se mezclan en almacenamiento. Solo se combinan en el momento de puntuar.

### 4.2. Evidencia por juego: señal `s ∈ [−1, 1]` y peso `α`

**Explícita** (sustituye a la implícita):

| Origen | s | α |
| --- | --- | --- |
| Favorito (≥ 2 h): «alta baraja» | +1,0 | 2,5 |
| Favorito casi sin jugar (< 2 h) | +0,7 | 1,2 |
| Me gusta (jugado) | +0,6 | 1,0 |
| Completado (sin otra opinión) | +0,5 | 0,8 |
| Abandonado voluntariamente | −0,4 | 0,6 |
| No me gusta | −0,8 | 1,0 |
| Lo probé y no me gustó | −1,0 | 1,0 |
| «Buena idea» (no jugado) | +0,3 | 0,4 |

*Abandonado* pesa poco a propósito: abandonar suele ser falta de tiempo, no de gusto.

**Implícita** (solo si hay horas conocidas y ≥ 1 h):

```
h_ref = max(10, percentil 75 de las horas jugadas del usuario)
e = min(1, ln(1+h) / ln(1+h_ref))
s = 0,6 · e                                   # nunca supera a una opinión explícita
α = 0,5
    × 0,5   si el juego es principalmente multijugador online (pvp/online sin modo individual)
    × (0,6 + 0,4·e^(−días_desde_última_vez / 365))
```

Al construir el perfil (§4.4), **todo α —explícito o implícito— se multiplica por `conf_g`**: una opinión sobre un juego sin clasificar no dice nada sobre dimensiones. La evidencia sí se conserva para el factor D de ese juego.

Decisiones clave, que responden a la pregunta 1 de la sección 23 (horas frente a disfrute):

- **Las horas solo son evidencia positiva.** Menos de una hora no significa que no te guste (quizá lo compraste ayer).
- **Escala logarítmica y relativa al propio usuario.** 40 horas para quien juega mucho no es lo mismo que para quien juega poco.
- **Descuento social.** El caso de las «100 horas con amigos» del Documento 01: el multijugador online acumula horas por motivos sociales, así que cuenta la mitad.
- **Techo de 0,6.** Ninguna cantidad de horas iguala a un «favorito» explícito.
- **Los favoritos mandan (1.3).** La colección Favoritos de Steam es la señal más fuerte que da el jugador sin decirnos nada: un favorito pesa lo que cinco juegos de 100 horas. Los favoritos sin jugar también son gusto (s = 0,7) y además se guardan para después (bonificación ×1,10). En la biblioteca real, 37 favoritos: 29 jugados y 8 sin empezar (Kingdom Hearts, Solasta II…).

### 4.3. Línea base `μ`

Sin línea base, si casi todos tus juegos tienen combate, el sistema concluiría que te encanta el combate. `μ` es la media de dimensiones de **tu biblioteca**, contraída hacia un prior de 0,3 con peso 10 (para que las bibliotecas pequeñas no den medias ruidosas):

```
μ_k = (Σ conf_g·x_g,k + 10·0,3) / (Σ conf_g + 10)
x̃_g = x_g − μ        # «en qué se desvía este juego de lo que sueles tener»
```

### 4.4. Afinidad por dimensión `P` y su confianza

```
α'_g = α_g · conf_g
P_k = clamp( 2 · Σ α'_g·s_g·x̃_g,k / (λ + Σ α'_g·|s_g|) , −1, 1 )      λ = 2
W_k = Σ α'_g·|s_g|·|x̃_g,k|
conf_k = W_k / (W_k + 1)
```

`λ` actúa como prior: con poca evidencia, `P` se queda cerca de 0 (neutral). Después se aplica la capa 1:

```
P_k ← clamp(P_k + E_k, −1, 1)        E_k ∈ {+0,5 «me encanta», +0,25, −0,25, −0,5 «lo odio»}
conf_k ← max(conf_k, 0,8) si el usuario lo ha declarado
```

### 4.5. Afinidad por etiqueta `Q`

Captura matices que las 12 dimensiones no ven («te gustan los roguelikes», no solo «el combate»). Se calcula como *lift* sobre tu señal media, solo con etiquetas presentes en ≥ 2 juegos con evidencia y **excluyendo las de contenido y metadatos** (*Sexual Content*, *Gore*, *Singleplayer*, *Steam Achievements*…): no se aprenden gustos de eso ni se muestran en el perfil.

```
Q_t = clamp( (señal media ponderada de juegos con t − señal media global) · n_t/(n_t + 2), −1, 1 )
```

---

## 5. Puntuación

Cada factor está en [0, 1]. Los pesos de partida son los del Documento 01.

| Factor | Peso | Qué mide |
| --- | --- | --- |
| A — Afinidad | 30 | Cuánto encaja el tipo de juego con tus gustos |
| D — Evidencia de disfrute | 20 | Evidencia sobre **este** juego concreto |
| C — Contexto | 20 | Encaje con el momento (solo en Mood) |
| N — Descubrimiento | 15 | Novedad o reencuentro |
| V — Disponibilidad | 10 | Instalado, no instalado o desconocido |
| R — Variedad | 5 | Diferencia frente a lo que has jugado o visto recientemente |
| K — Intuición colectiva | 15 | Lo juega la gente con tus mismos gustos (§5.8) |
| M — Momento | 6 | Va en la línea de lo que estás jugando estas semanas (§5.9) |

Un factor sin datos vale `None` y su peso se reparte entre los demás (como C sin Mood). Así, un juego de Riot o un exclusivo de Epic, que nunca aparecen en «Más como este», no salen castigados.

### 5.1. A — Afinidad

```
contrib_k = P_k · x̃_g,k                       # contribución explicable de cada dimensión
a_dim = 0,5 + 0,5·tanh(2 · Σ contrib_k)
a_tag = 0,5 + 0,5·tanh(2 · media(Q_t·w_t))    # 0,5 si no hay etiquetas con soporte
A = 0,75·a_dim + 0,25·a_tag
A ← 0,5 + conf_g·(A − 0,5)                    # ficha pobre → neutral
```

### 5.2. D — Evidencia de disfrute

Definición precisa del factor que el Documento 01 dejaba abierto:

```
si hay evidencia propia (§4.2):       D = 0,5 + 0,5·s_g
si no, y hay ≥ 20 reseñas:             q = límite inferior de Wilson (95 %) del % positivo
                                       D = clamp(0,5 + 0,6·(q − 0,70), 0,2, 0,8)
si no:                                 D = 0,5
```

Para los juegos sin jugar, la única evidencia de disfrute disponible es la de otros jugadores, así que se usa, pero acotada entre 0,2 y 0,8 para que nunca pese más que tu propio gusto. Wilson evita que un juego con 5 reseñas al 100 % parezca mejor que uno con 50.000 al 95 %.

### 5.3. C — Contexto

Ver §7. **Sin contexto, C no existe y su peso se redistribuye proporcionalmente** entre los demás factores (corrige la incoherencia I1 de la revisión).

### 5.4. N — Descubrimiento

| Situación | N |
| --- | --- |
| Nunca iniciado (0 h conocidas) | 1,0 |
| Apenas probado (< 2 h, sin opinión negativa) | 0,8 |
| Horas desconocidas, sin opinión | 0,7 |
| Olvidado: > 180 días sin jugar y D ≥ 0,6 | 0,6 |
| Jugado con normalidad / declarado «ya jugado» | 0,3 |
| Completado | 0,1 |

El «reencuentro» (0,6) implementa la intención del Documento 01 de recuperar juegos olvidados sin penalizar la antigüedad.

### 5.5. V — Disponibilidad

`1,0` instalado · `0,6` no instalado · `0,5` desconocido. El filtro «solo instalados» (§6) es una opción aparte.

### 5.6. R — Variedad

```
R = 1 − max sim(g, h)   para h ∈ jugados en los últimos 14 días ∪ mostrados en las últimas 5 generaciones
```

### 5.7. Penalizaciones y bonificaciones (multiplicativas)

```
S = min(100, 100 · [Σ_activos w_i·X_i / Σ_activos w_i] · M)
```

| Condición | Multiplicador |
| --- | --- |
| Jugado en las últimas 24 h | × 0,85 (suave: «sigue con él» es válido) |
| Mostrado y no elegido (k veces en 7 días) | × 0,85^k |
| «No me interesa» (k veces) | × 0,5^k (y exclusión a partir de 2) |
| Coincide con una regla `avoid` del usuario | × 0,5 por regla |
| Completado y no marcado «quiero rejugarlo» | × (0,2 + 0,8·rejugabilidad) |
| Guardado para después | × 1,10 |
| *(Mood)* Exceso de exigencia | §7.4 |

La penalización de completados responde a la pregunta 6 de la sección 23: un juego narrativo lineal terminado queda casi fuera (× 0,46 en la prueba); un roguelike terminado apenas se ve afectado (× 0,87).

### 5.8. K — Intuición colectiva («Más como este»)

Las etiquetas describen el juego; no dicen qué juegos **gustan a la misma gente**. Steam sí lo sabe: su página «Más como este» (`/recommended/morelike/app/<id>/`) devuelve, por relevancia, los juegos que su filtrado colaborativo relaciona con uno dado. Es la idea de Steam Play Next, pero aplicada a toda tu biblioteca multiplataforma y explicada.

El spike pide esa lista para tus **juegos clave** (favoritos y los que tienen ≥ 2 h entre los 80 más jugados; `--similar all` para todos). Después, para cada juego `c` de tu biblioteca:

```
bruto(c) = Σ_semillas e   s_e · min(1, α_e) / (1 + puesto_de_c_en_lista(e) / 10)
K(c)     = 0,5 + 0,5 · tanh(bruto(c) / 3)
```

- Una semilla que te gustó suma; una que no te gustó resta (s negativa).
- El puesto 10 de la lista pesa la mitad que el 1.
- K = 0,5 si hay datos colaborativos pero el juego no aparece en ninguna lista; `None` si no hay datos o el juego no tiene ficha de Steam.

En el hueco de descubrimiento, K pesa 25 (más que A): es exactamente «puede que te guste aunque tus etiquetas no lo digan».

### 5.9. M — Momento

```
v      = Σ_g h2s_g · (x_g − μ) / Σ h2s_g        # juegos con ≥ 1 h en las últimas 2 semanas
M(g)   = 0,5 + conf_g · 0,5 · cos(v, x_g − μ)
```

No sustituye a R: R evita casi-duplicados de lo reciente; M premia la **dirección** de lo que te está apeteciendo estas semanas. Si estás en racha de JRPG, otro JRPG distinto sube un poco.

---

## 6. Filtros duros

Se aplican antes de puntuar, en este orden. Cada exclusión se cuenta por motivo.

| Código | Condición |
| --- | --- |
| `no_es_juego` | Tipo distinto de `game` (banda sonora, herramienta, software, demo…) |
| `bloqueado` | Lista personal |
| `oculto_en_steam` | El usuario lo ocultó en Steam (en tu biblioteca: 90 juegos) |
| `contenido_excluido` | §3.6 |
| `pendiente_clasificacion` | §3.6, mientras no se revise |
| `regla_usuario` | Etiqueta con regla `never` entre las 10 primeras |
| `no_le_gusto` | «Lo probé y no me gustó» |
| `no_volver_a_recomendar` | Marcado expresamente |
| `no_le_interesa` | «No me interesa» ≥ 2 veces |
| `hoy_no` | «Hoy no me apetece» (caduca a las 24 h) |
| `ya_mostrado_en_sesion` | «Otra recomendación» en la sesión actual |
| `no_instalado` | Solo si el usuario activa «solo instalados» |

**Resultado vacío.** El motor devuelve los tres motivos más frecuentes en lenguaje natural, por ejemplo: *«No encontramos ningún juego que recomendar: 12 los has bloqueado; 3 están pendientes de revisar su contenido»*. Cubre el caso «Sin candidatos válidos → explica por qué» de la sección 16.

---

## 7. Contexto (Mood Gaming, fase 2)

Se especifica ahora para que la arquitectura del MVP no lo impida, aunque se implementa en la fase 5.

### 7.1. Vector de sesión

| Campo | Rango | Pregunta típica |
| --- | --- | --- |
| energía | 0–1 | ¿Cuánta caña te apetece? |
| concentración | 0–1 | ¿Cuánto quieres pensar? |
| minutos | entero | ¿Cuánto tiempo tienes? |
| social | solo / coop / pvp | ¿Solo o acompañado? |
| motivación | pesos sobre dimensiones | ¿Qué te apetece: explorar, construir, una historia…? |
| familiaridad | known / new / surprise | ¿Algo conocido, algo nuevo o sorpréndeme? |

Cualquier campo puede quedar vacío (el cuestionario puede terminar antes de tiempo).

### 7.2. C — Encaje con el contexto

Media ponderada de los subencajes disponibles:

```
energía:        1 − |energía − intensidad|                                  (peso 1,0)
concentración:  1 − max(0, complejidad − conc) − 0,3·max(0, conc − complejidad)   (1,0)
tiempo:         1 − max(0, sesión_larga − min(1, minutos/120))               (0,8)
social:         1 si el modo está soportado, 0 si no                          (1,2)
motivación:     Σ peso_d·x_d / Σ peso_d                                       (1,2)
```

**Familiaridad**: `new` duplica el peso de N; `known` anula N y multiplica D por 1,5; `surprise` desactiva la compuerta de §7.3.

### 7.3. Compuerta de afinidad: «el estado de ánimo no sustituye al perfil»

En Mood, **solo compiten los juegos en la mitad superior por afinidad**. Después se aplica el contexto dentro de ese grupo. Primero lo que te gusta, luego lo que encaja hoy.

> **Hallazgo del prototipo.** Sin compuerta, al estratega agotado se le recomendaba un juego de plataformas casual: el contexto (C = 0,91) compensaba una afinidad baja (A = 0,33). Es exactamente el comportamiento que el Documento 01 prohíbe.

### 7.4. Exceso de exigencia

Si el juego exige claramente más de lo que ofreces hoy, se penaliza de forma multiplicativa (no se puede compensar con afinidad):

```
M ×= 1 − 0,8·max(0, complejidad − concentración − 0,15)
M ×= 1 − 0,8·max(0, intensidad − energía − 0,15)
```

Con ambos mecanismos, el estratega agotado recibe un *city builder* tranquilo en lugar de su *grand strategy* habitual o de un juego de plataformas (prueba `test_mood_tired_strategist`).

### 7.6. Contexto implícito: la hora (1.3)

Sin Mood, la hora ya dice algo de la partida que te apetece:

| Momento (hora local) | Contexto deducido |
| --- | --- |
| 0:00–5:59 | energía 0,35, concentración 0,4, 45 min |
| 23:00–23:59 | energía 0,45, concentración 0,5, 60 min |
| Sábado y domingo, 10:00–20:59 | 180 min |
| Lunes a viernes, 7:00–15:59 | 45 min |
| Resto | nada |

Reglas: C pesa 8 en lugar de 20, no hay compuerta de afinidad (§7.3) ni penalización por exceso de exigencia (§7.4), la tarjeta lo explica («Son altas horas: algo que no te pida demasiado») y se apaga en Ajustes. La barra rápida de tiempo de «Decidir» es contexto explícito y sustituye a la hora.

---

## 8. Selección y diversidad

Los candidatos se ordenan por S (empates por id) y se rellenan tres huecos:

**Hueco 1 — Alta afinidad.** El mejor S entre los juegos con `conf_g ≥ 0,4` (si no hay ninguno, el mejor S sin más).

**Hueco 2 — Alternativa diferente.** MMR (*Maximal Marginal Relevance*) con restricción dura:

```
elegir argmax  S − 0,15·100·max sim(g, elegidos)
con max sim(g, elegidos) < 0,75
```

**Hueco 3 — Descubrimiento.** Entre los candidatos con `N ≥ 0,8` (no iniciados o apenas probados), `A ≥ 0,45` (nunca algo contrario a tus gustos) y `max sim < 0,75` respecto a los anteriores, se vuelve a puntuar con pesos de descubrimiento:

| A | D | N | U | V | R | K |
| --- | --- | --- | --- | --- | --- | --- |
| 20 | 10 | 25 | 15 | 10 | 5 | 25 |

donde **U es la incertidumbre**: cuánto del juego cae en dimensiones de las que aún sabemos poco de ti.

```
U = Σ x_g,k·(1 − conf_k) / Σ x_g,k
```

Esto responde a las preguntas 3 y 5 de la sección 23: el equilibrio entre lo seguro y el descubrimiento está **estructurado por huecos** (uno de cada tipo), y el bucle de géneros se rompe porque el hueco 3 busca precisamente donde el perfil es más incierto. Cada descubrimiento elegido genera evidencia nueva en esa zona.

**Relleno.** Si algún hueco queda vacío (biblioteca pequeña o muy filtrada), se completa con los siguientes por S. Si hay menos de tres candidatos, se devuelven los que haya.

**Otra recomendación.** Añade los juegos mostrados a `ya_mostrado_en_sesion` y vuelve a calcular. Se puede aplicar a un solo hueco (sustituir una tarjeta) o a los tres.

**Calibración (medida con el prototipo).** Con `γ = 0,35` y similitud máxima 0,85 (primera propuesta), el hueco 2 caía al percentil 59 de disfrute real: demasiado castigo por parecido. Con `γ = 0,15` y 0,75 sube al percentil 86, manteniendo la similitud máxima entre recomendaciones por debajo de 0,72.

### 8.5. Continuar

Si hay un juego candidato no completado con **≥ 1 h jugada en las últimas dos semanas** (Steam guarda este dato en local, así que no hacen falta instantáneas) y sin opinión negativa, se ofrece como «Continuar con X» **encima** de las tres tarjetas y se retira de los huecos. Si hay varios, el de más horas recientes. Responde al caso «ayer jugué dos horas y me está encantando» (I7 de la revisión) sin gastar un hueco.

### 8.6. Ruleta (modo 02 del Documento 01)

**Quién decide qué.** El motor decide **qué entra** en la ruleta; la ruleta decide **qué sale**.

1. **Candidatos.** Los mismos filtros duros (§6) y la misma puntuación (§5). De los 40 mejores (o 4·n), se eligen `n` (6 u 8) con MMR: `S − 0,15·100·max sim`, con similitud máxima 0,80 entre casillas (1.3: con 0,85 salían tres Final Fantasy en tu ruleta; la saga se detecta ahora también en «Final Fantasy XV: Windows Edition»). Si no hay bastantes, segunda pasada que solo evita la misma franquicia. Determinista: misma entrada, misma ruleta.
2. **Mood.** Si hay contexto, se aplica la misma compuerta de afinidad (§7.3).
3. **Azar real e igualitario.** Todas las casillas miden 360°/n, así que la probabilidad es la misma. La interfaz gira con física: velocidad inicial y frenada aleatorias con `crypto.getRandomValues`. El usuario pulsa «Para» cuando quiere, o frena sola entre 4,5 y 7 s. El ganador es la casilla que queda bajo el puntero. El motor no conoce el resultado de antemano y no lo puede amañar.
4. **Feedback.** Girar no enseña nada al motor. «Jugar» cuenta como «Lo he elegido» (§10). «Hoy no, quítalo y gira» cuenta como «Hoy no me apetece» y vuelve a cargar la ruleta.
5. **Calidad medida.** En los jugadores sintéticos, las 8 casillas caen de media por encima del percentil 70 de disfrute real (prueba `test_roulette_candidates_are_valid_distinct_and_deterministic`). Cualquier resultado es una buena apuesta.

---

## 9. Explicaciones

### 9.1. Regla de fidelidad

**Una explicación solo puede citar un factor que haya sumado puntuación.** Está comprobado por la prueba `test_explanations_are_faithful`.

### 9.2. Por qué encaja contigo (máximo 4)

0. **Intuición colectiva (1.3)**: si K ≥ 0,62 → *«A la gente a la que le gusta Dark Souls III, uno de tus favoritos, le suele gustar este»* (la semilla que más aportó a K).
1. **Ancla**: el juego con evidencia positiva (s ≥ 0,5) más parecido (sim ≥ 0,6) → *«Se parece a Hades, que te gustó»* (o *«…, uno de tus favoritos»*). Es la explicación más honesta y la más persuasiva.
2. **Dimensiones**: las tres con mayor `contrib_k`, siempre que `P_k ≥ 0,15` y `x̃_g,k ≥ 0,10` → frase propia de cada dimensión, p. ej. *«Te gusta explorar y aquí hay mucho que descubrir»* (`DIM_REASON` en el prototipo).
3. **Comunidad**: si D ≥ 0,6 y no hay evidencia propia → *«Está muy bien valorado por quienes lo han jugado»*.
4. Si nada aplica → *«Es una apuesta para conocer mejor tus gustos»* (honesto con la incertidumbre).

### 9.3. Qué tiene de interesante ahora

Según N (*No lo has empezado* / *Apenas lo probaste* / *Hace mucho que no lo juegas y te gustó*), V (*Ya está instalado*), C ≥ 0,7 (*Encaja con lo que te apetece hoy*) y, en el hueco 3 con U > 0,5, *Explora un tipo de juego del que aún sabemos poco sobre ti*.

### 9.4. Qué debes saber

Dificultad ≥ 0,8 · sesión larga ≥ 0,75 · complejidad ≥ 0,8 · principalmente multijugador online · no instalado · ficha con confianza < 0,3.

### 9.5. Etiqueta cualitativa (propuesta I2 de la revisión)

Se basa en **A**, no en S, porque S está inflado por novedad y disponibilidad (casi todo juego sin empezar e instalado supera 60):

| A | Etiqueta |
| --- | --- |
| ≥ 0,75 | Muy buena coincidencia |
| ≥ 0,60 | Buena coincidencia |
| < 0,60 y K ≥ 0,70 | **Corazonada**: tus etiquetas no lo ven claro, pero la gente con tus gustos sí |
| < 0,60 | Exploratoria |
| hueco 3 | Descubrimiento |

Umbrales calibrados con la distribución del prototipo: solo el 20 % superior de la biblioteca supera 0,70 de A, y las recomendaciones del hueco 1 están entre 0,71 y 0,94.

### 9.6. Incertidumbre

Si una recomendación de los huecos 1–2 tiene una ficha poco fiable, o la biblioteca aún se está analizando, el motor añade un aviso general (*«Todavía tenemos poca información sobre tus gustos en algunos tipos de juego»*, *«Seguimos analizando tu biblioteca…»*).

---

## 10. Feedback

### 10.1. Semántica de cada respuesta

Incluye las propuestas I3 e I4 de la revisión: «Descartar» abre los motivos, y «Me gusta» depende de si el juego se ha jugado.

| Respuesta | Perfil (capa 2) | Estado del juego | Corto plazo |
| --- | --- | --- | --- |
| **Lo he elegido** | — (la evidencia llega con las horas) | Se registra la elección y las horas en ese momento | Se quita de «mostrado y no elegido» |
| **Me gusta** (jugado) | s = +0,6, α = 1,0 | — | — |
| **Buena idea** (no jugado) | s = +0,3, α = 0,4 | Guardado para después | — |
| Descartar → **Hoy no me apetece** | **Ninguno** | — | Excluido 24 h |
| Descartar → **No me interesa** | Ninguno directo | Contador +1 | × 0,5; excluido a la 2.ª vez |
| Descartar → **Ya lo he jugado** | Ninguno (sin opinión) | Marcado como jugado (N = 0,3) | Pregunta opcional en la misma tarjeta: 👍 / 👎 / «¿Lo volverías a jugar?» |
| Descartar → **Lo probé y no me gustó** | s = −1,0, α = 1,0 | Excluido permanentemente | — |
| Descartar sin motivo | Igual que «hoy no» | — | Excluido 24 h |
| **Guardar para después** | — | × 1,10 | — |
| **Otra recomendación** | — | — | Excluido en la sesión |
| No volver a recomendar / Quiero rejugarlo / Bloquear | — | Banderas permanentes | — |

Ninguna acción modifica las preferencias de la capa 1. El sistema puede **sugerir** actualizarlas cuando detecte contradicciones (por ejemplo, «dices que no te gustan los juegos por turnos, pero has marcado tres como favoritos»), nunca hacerlo solo.

### 10.2. Persistencia necesaria (para el Documento 03)

- `feedback(id, game_id, action, timestamp, generation_id)`
- `recommendations(generation_id, timestamp, game_id, slot, score, parts_json, chosen)`
- `playtime_snapshots(game_id, sync_timestamp, hours)`: **imprescindible** para medir el resultado de las elecciones (§11.3) y para el «Continuar» (§16).

---

## 11. Evaluación: cómo saber si recomienda bien

Responde a la pregunta 7 de la sección 23: hay tres niveles, y solo el último depende del usuario.

### 11.1. Invariantes (pruebas automáticas, deben cumplirse siempre)

- Nunca un no-juego, un bloqueado, un excluido por contenido, un pendiente de clasificación ni un «no me gustó».
- Nunca duplicados ni dos juegos de la misma franquicia en una tanda.
- Tres recomendaciones si hay al menos tres candidatos.
- Determinismo: misma entrada, misma salida.
- Explicaciones fieles.
- «Hoy no me apetece» no modifica el perfil.
- Las horas desconocidas no se tratan como cero.

### 11.2. Calidad con jugadores sintéticos

Seis jugadores sintéticos con un gusto oculto (estratega, explorador narrativo, roguelike de acción, cozy, competitivo con amigos y superviviente-constructor). Se simulan bibliotecas de 8 a 1.500 juegos con horas, abandonos, completados, sesgo social e instalación, y se mide lo siguiente:

| Métrica | Resultado actual | Umbral en test |
| --- | --- | --- |
| Correlación perfil recuperado ↔ gusto oculto (horas + onboarding) | 0,81 de media, 0,70 en el peor caso | > 0,70 |
| Solo con horas | 0,71 | — |
| **Solo con el onboarding (≈ 7 juegos marcados, sin horas)** | **0,73** | — |
| Percentil medio de disfrute real, hueco 1 | 0,92 | > 0,85 |
| Percentil medio, hueco 2 | 0,86 | > 0,70 |
| Percentil medio, hueco 3 (descubrimiento) | 0,69 | > 0,55 |
| (Azar) | 0,50 | — |

**Lectura honesta de estos números.** Los jugadores sintéticos «ven» los juegos a través de la misma tabla de etiquetas que usa el motor, así que el resultado es optimista: demuestra que **la mecánica funciona** (el perfil se recupera, los huecos hacen lo que deben, las penalizaciones no rompen nada), **no** que la tabla de etiquetas refleje bien los gustos reales. Eso solo se puede medir con datos reales (§11.3).

El dato más útil para el producto: **marcar unos 7 juegos en el onboarding aporta tanta información como todo el historial de horas.** Justifica la propuesta H2 de la revisión.

### 11.3. Calidad real (local, sin telemetría)

**Métrica principal — resultado de la elección:** al pulsar «Lo he elegido» se guardan las horas de ese juego. En las sincronizaciones siguientes:

| Δ horas a 7 días | Resultado |
| --- | --- |
| ≥ 1 h | Éxito |
| ≥ 15 min | Intento |
| < 15 min | No jugado |
| Horas no disponibles | Desconocido |

**Métricas secundarias**, calculadas en local y visibles en una pantalla de diagnóstico oculta:

- Tasa de aceptación: generaciones con «Lo he elegido» / generaciones.
- *Rerolls* antes de decidir (menos es mejor: mide la indecisión que PLAYMIND quiere reducir).
- Distribución de motivos de descarte.
- Éxito del hueco 3 (descubrimientos elegidos y jugados).
- Diversidad intra-tanda (similitud máxima media).
- Cobertura: % de la biblioteca recomendado al menos una vez en 30 días.

Para las pruebas con usuarios: un botón «Exportar diagnóstico» que genera un archivo con estas métricas (sin nombres de juegos si el usuario lo desea) para enviarlo voluntariamente.

---

## 12. Pseudocódigo

```text
function recommend(games, state, config, context = none):
    feats   ← { g.id: build_features(g) for g in games }              # §3
    profile ← build_profile(games, feats, state)                       # §4
    recent  ← jugados_últimos_14_días ∪ state.recent_shown

    candidates, excluded ← [], {}
    for g in games:
        reason ← exclusion_reason(g, feats[g], state)                  # §6
        if reason: excluded[reason] += 1 else candidates.add(g)
    if candidates is empty:
        return Result([], excluded, [explain_empty(excluded)])

    scored ← [score(g, feats, profile, state, recent, context) for g in candidates]   # §5
    if context and context.familiarity ≠ surprise:
        scored ← filter(scored, A ≥ cuantil_50(A))                     # §7.3
    sort scored by (−S, id)

    picks ← [best(scored where conf ≥ 0.4) or scored[0]]                # hueco 1
    picks += argmax(S − γ·100·maxsim(g, picks)) where maxsim < 0.75    # hueco 2
    disc  ← scored where N ≥ 0.8 and A ≥ 0.45 and maxsim < 0.75
    picks += argmax(rescore(disc, discovery_weights))                  # hueco 3
    fill picks up to 3 from scored                                     # relleno

    return Result([explain(p) for p in picks], excluded, notices)      # §9


function score(g, ...):
    A ← afinidad(P, x̃_g, Q, tags) contraída por conf_g
    D ← evidencia propia | Wilson(reseñas) | 0.5
    C ← context_match(g, context) | none
    N ← novelty(g);  V ← availability(g);  R ← 1 − maxsim(g, recent)
    base ← Σ w_i·X_i / Σ w_i  (solo factores activos)
    M ← Π penalizaciones (§5.7, §7.4)
    return min(100, 100·base·M), desglose
```

---

## 13. Parámetros (`engine.toml`)

Todos los valores de este documento. Valores iniciales; se recalibran tras el spike de Steam y con las métricas de §11.3.

```toml
[features]
tag_rank_weights   = [[5, 1.0], [10, 0.7], [20, 0.4]]
max_tags           = 20
confidence_full_at = 4.0
attr_prior_weight  = 0.5

[profile]
implicit_min_hours       = 1.0
implicit_max_signal      = 0.6
implicit_alpha           = 0.5
implicit_href_min        = 10.0
implicit_href_percentile = 0.75
social_discount          = 0.5
recency_floor            = 0.6
recency_days             = 365
baseline_prior           = 0.3
baseline_prior_weight    = 10
lambda                   = 2.0
conf_lambda              = 1.0
tag_lambda               = 2.0
tag_min_support          = 2

[profile.explicit]   # [señal, peso]
favorite = [1.0, 2.5]
favorite_wish = [0.7, 1.2]
liked = [0.6, 1.0]
completed = [0.5, 0.8]
abandoned = [-0.4, 0.6]
disliked = [-0.8, 1.0]
tried_disliked = [-1.0, 1.0]
interest = [0.3, 0.4]

[profile.explicit_pref_levels]
love = 0.5
like = 0.25
dislike = -0.25
hate = -0.5

[score.weights]
A = 30
D = 20
C = 20
N = 15
V = 10
R = 5
K = 15
M = 6

[score]
affinity_dim_share = 0.75
affinity_gain      = 2.0
review_min         = 20
review_center      = 0.70
recent_days        = 14
recent_generations = 5

[score.availability]
installed = 1.0
not_installed = 0.6
unknown = 0.5

[penalties]
played_24h               = 0.85
shown_not_chosen         = 0.85
not_interested           = 0.5
not_interested_exclude_after = 2
tag_avoid                = 0.5
completed_floor          = 0.2
bonus_saved              = 1.10

[selection]
slot1_min_conf        = 0.4
mmr_gamma             = 0.15
max_sim_slot2         = 0.75
max_sim_slot3         = 0.75
discovery_min_novelty = 0.8
discovery_min_affinity = 0.45

[selection.discovery_weights]
A = 20
D = 10
N = 25
U = 15
V = 10
R = 5
K = 25

[collab]
rank_halflife = 10.0
scale = 3.0
explain_min = 0.62
momentum_min_hours = 1.0

[mood]
affinity_gate_quantile = 0.5
overshoot_tolerance    = 0.15
overshoot_strength     = 0.8
implicit_context_weight = 8

[explain]
labels       = [[0.75, "Muy buena coincidencia"], [0.60, "Buena coincidencia"]]
min_pref     = 0.15
min_dev      = 0.10
anchor_min_sim    = 0.6
anchor_min_signal = 0.5
uncertain_conf    = 0.3
```

---

## 14. Casos de prueba (todos implementados en `tests/test_engine.py`)

| # | Caso | Comportamiento esperado |
| --- | --- | --- |
| 1 | Invariantes en 6 perfiles × 3 tamaños (8, 120, 1.000) | §11.1 |
| 2 | Determinismo | Misma salida en dos ejecuciones |
| 3 | Toda recomendación tiene motivos y etiqueta | — |
| 4 | Fidelidad de explicaciones | Ninguna razón sin contribución positiva |
| 5 | Recuperación del gusto oculto | Correlación media > 0,70 |
| 6 | Mejor que el azar, por hueco | Percentiles > 0,85 / 0,70 / 0,55 |
| 7 | 300 h en un shooter competitivo con amigos + exploración | Exploración > competitividad en el perfil |
| 8 | Opinión explícita frente a horas | Favorito con 3 h pesa más que 300 h con «no me gusta» |
| 9 | «Hoy no me apetece» | Perfil idéntico; juego excluido |
| 10 | «Lo probé y no me gustó» | Excluido; baja la afinidad de sus dimensiones |
| 11 | «No me interesa» | × 0,5 la primera vez; excluido la segunda |
| 12 | Completados | Lineal × < 0,5; roguelike × > 0,8; «rejugar» lo restaura |
| 13 | Horas desconocidas | Sin evidencia; N = 0,7 |
| 14 | Biblioteca de 2 juegos / todos bloqueados | 2 recomendaciones / vacío con explicación |
| 15 | «Otra recomendación» × 3 | La segunda tanda no repite ninguno |
| 16 | Contenido | *Sexual Content* abajo: permitido; arriba: pendiente; descriptor adulto: excluido |
| 17 | Regla «nunca por turnos» | Ningún juego por turnos |
| 18 | **Estratega agotado** (Mood) | Sin contexto: *grand strategy*; agotado: *city builder* tranquilo, nunca plataformas |
| 19 | Redistribución de pesos sin contexto | S calculado sobre 80, no sobre 100 |
| 20 | Resultado de elección | Éxito / intento / no jugado / desconocido |
| 21 | Rendimiento | 1.500 juegos + 50 no-juegos en < 5 s (Python) |
| 22 | Juegos sin clasificar | No alteran el perfil; su opinión se conserva para D |

Pendientes de añadir cuando haya datos reales: biblioteca con muchos títulos sin metadatos, biblioteca con muchos duplicados entre launchers (V1.1) y regresión con una biblioteca real anonimizada.

---

## 15. Respuestas a las siete preguntas de la sección 23

| Pregunta | Respuesta | Dónde |
| --- | --- | --- |
| 1. Inferir gustos por horas sin confundir tiempo con disfrute | Las horas solo son evidencia positiva, logarítmica, relativa al usuario, con techo de 0,6, descuento social y recencia; lo explícito las sustituye | §4.2 |
| 2. Clasificar miles de juegos sin etiquetarlos a mano | Tabla etiqueta → dimensiones (noisy-OR) y atributos (media ponderada), con confianza por ficha y corrección manual | §3 |
| 3. Equilibrar lo seguro con el descubrimiento | Tres huecos con propósito distinto; el tercero con pesos propios y mínimo de afinidad | §8 |
| 4. Medir similitud | Coseno de dimensiones + Jaccard ponderado de etiquetas + franquicia | §3.5 |
| 5. Evitar el bucle de géneros | Penalización por mostrado y no elegido, variedad frente al historial, diversidad MMR y bonus de incertidumbre en el hueco 3 | §5.6–5.7, §8 |
| 6. Jugados que no se quieren rejugar | Rejugabilidad × completado; «Ya lo he jugado» baja la novedad; banderas «no volver» y «rejugar» | §5.4, §5.7, §10 |
| 7. Evaluar sin depender de valoraciones | Invariantes + jugadores sintéticos + resultado objetivo de la elección (Δ horas a 7 días) | §11 |

---

## 16. Decisiones abiertas

1. ~~«Continuar»~~ → especificado en §8.5 e implementado. Queda por decidir si entra en la 1.0 (coste casi nulo).
2. ~~Recalibrar `tag_map.json` con datos reales~~ → hecho: 341 etiquetas y un 99 % de cobertura ponderada en tu biblioteca. Pendiente: revisar a mano los **valores** (no solo la cobertura) de las 30 etiquetas más frecuentes.
3. **Fuente de reseñas para D.** Resuelto en el spike: se leen de la página de la tienda, en la misma petición que las etiquetas. Si en el Documento 03 se elige otra fuente sin reseñas, D queda en 0,5 para los juegos sin jugar (ya soportado).
4. **Pesos definitivos.** Los del Documento 01 funcionan bien en simulación. No los cambiaría sin datos reales (§11.3).
5. **Contradicciones de perfil (§10.1).** Definir el umbral exacto para sugerir una revisión de preferencias. Propuesta: tres o más evidencias explícitas en contra de una preferencia declarada.

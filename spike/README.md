# PLAYMIND — Spike técnico de Steam y del resto de plataformas

Mide con **tu biblioteca real** cuánta información se puede conseguir de Steam, a qué ritmo y con qué
calidad (riesgos R1–R4 de `docs/00-revision-documento-01.md`). Genera además una biblioteca que el
motor puede usar: así puedes probar las recomendaciones con tus juegos.

**Privacidad:** solo lee archivos de Steam (no los modifica), no pide contraseñas y todo se guarda en
`spike/out/` (excluido de git). La parte de red solo consulta páginas públicas de la tienda por appid.

## Uso (PowerShell o CMD, Python 3.10+)

```powershell
cd D:\PLAYMIND\spike
python spike.py --offline        # 1) solo archivos locales: segundos
python spike.py                  # 2) + metadatos de 60 juegos priorizados (~6-8 min)
python spike.py --sample 300     # 3) más cobertura (relanzar reutiliza la caché)
```

Opcional, lista completa de juegos comprados: crea tu clave personal en
https://steamcommunity.com/dev/apikey y ejecuta `set STEAM_API_KEY=TU_CLAVE` antes de `python spike.py`.
La clave no se guarda en ningún archivo.

Resultado: `out/report.md` (informe) y `out/library.json` (para el motor).

## Probar el motor con tus juegos

```powershell
cd D:\PLAYMIND\prototype
python cli.py onboarding     # marca 3-5 favoritos y 1-3 que no te gustaron (30 s)
python cli.py                # ¿a qué juego hoy?
python cli.py perfil         # qué ha aprendido de ti
python cli.py mood --energia 2 --concentracion 3 --minutos 45
```

Todos los comandos: `python cli.py ayuda`.

## Otras plataformas (`launchers.py`)

GOG Galaxy 2.0 (propiedad de todo lo conectado a Galaxy: Epic, GOG, Ubisoft…), Epic Games Launcher, Riot Client, app Xbox, Ubisoft Connect, Amazon Games e itch. Todo en solo lectura y sobre copias temporales. `--no-platforms` para leer solo Steam. Diagnóstico detallado: `python probe_launchers.py`.

## Fuentes que se prueban

| Fuente | Qué da | Nota para el producto |
| --- | --- | --- |
| Archivos locales | Instalados, horas, última partida, horas 2 semanas, favoritos, ocultos | Base del MVP, sin red |
| `appdetails` | Tipo, géneros, categorías, descriptores de contenido | Pública, con límite de peticiones |
| `appreviews` | Reseñas positivas / totales | Pública |
| Etiquetas de la página de la tienda | Etiquetas de usuario ordenadas | *Scraping*: válido para el spike, a decidir en el Doc. 03 |
| SteamSpy | Etiquetas con votos | Servicio de terceros |
| `GetOwnedGames` | Propiedad completa | Necesita clave personal y perfil con detalles públicos |

## Pruebas

`python -m unittest discover -s tests -v` (usa una instalación de Steam simulada).

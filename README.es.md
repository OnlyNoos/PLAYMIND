<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/branding/noos-readme-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="docs/branding/noos-readme-light.png">
  <img alt="Noos — Open to interpretation" src="docs/branding/noos-readme-dark.png" width="1280">
</picture>

# PLAYMIND

[Read in English](README.md)

¿Tienes un rato y no sabes a qué jugar? PLAYMIND te propone juegos de tu biblioteca y te cuenta por qué te pueden apetecer hoy.

Creado por **Noos de ElswynStudio**. Aplicación gratuita y de código abierto para Windows.

## Descargar

En [GitHub Releases](https://github.com/OnlyNoos/PLAYMIND/releases/latest) están el instalador para Windows x64 y la edición portátil. El instalador funciona sin permisos de administrador. Para usar la edición portátil, extrae el ZIP completo y abre `PLAYMIND.exe`.

PLAYMIND admite inglés y español. La versión de escritorio sigue el idioma de Windows y la versión web sigue las preferencias del navegador. Si el idioma no está disponible, utiliza el inglés. Puedes cambiarlo en **Ajustes → Idioma de la aplicación**.

- **Decidir** propone juegos que encajan con tus horas, favoritos, estilos y colecciones. Cada carta explica el motivo.
- **Mood** ajusta el reparto a tu tiempo, energía y compañía. **Jugar ya** prioriza lo que puedes abrir en ese momento.
- **Biblioteca** reúne los juegos que PLAYMIND encuentra en las tiendas compatibles. La cobertura depende de qué lanzadores y datos haya disponibles en tu equipo.
- **Ruleta** sortea entre candidatos que encajan con tu perfil y tus filtros.

La biblioteca, las opiniones y la caché se guardan en `%LOCALAPPDATA%\PLAYMIND`. PLAYMIND consulta fuentes públicas para completar fichas y carátulas. Al cerrar la ventana, queda en la bandeja del sistema. Para cerrarlo del todo, haz clic derecho en el icono de cartas y elige **Salir**.

## Ejecutar desde el código

Con Python 3.12 para Windows, ejecuta `PLAYMIND.bat` desde la carpeta del repositorio. La interfaz abre en el navegador y empieza con una lectura provisional de la biblioteca.

```powershell
py -3.12 -m unittest discover -s prototype/tests
py -3.12 -m unittest discover -s spike/tests
```

Para compilar la aplicación de escritorio necesitas Inno Setup 6. El script instala las dependencias de compilación y deja el ejecutable en `build\dist\PLAYMIND` y el instalador en `build\installer`.

```powershell
py -3.12 -m venv .venv
powershell -ExecutionPolicy Bypass -File build\build.ps1 -PythonPath .venv\Scripts\python.exe
```

El motor y la interfaz están en [prototype](prototype/README.md). La lectura de bibliotecas está en [spike](spike/README.md). En [docs](docs) están la [definición del producto](docs/01-product-definition.md), la [especificación del motor](docs/02-recommendation-engine.md) y el [estudio con perfiles ficticios](docs/estudio-uso-5-meses/seguimiento-0.7.md).

## Contribuir

Puedes usar el código, adaptarlo y compartir tu propia versión respetando la [licencia MIT](LICENSE). Si abres una incidencia, indica la versión de PLAYMIND, el lanzador afectado y los pasos para reproducirla. Puedes enviar mejoras mediante un pull request.

**Autoría y copyright de PLAYMIND © 2026 Noos de ElswynStudio.** Consulta los [avisos de componentes de terceros](THIRD_PARTY_NOTICES.md) para las fuentes y dependencias incluidas.

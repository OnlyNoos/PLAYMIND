<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/branding/noos-readme-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="docs/branding/noos-readme-light.png">
  <img alt="Noos — Open to interpretation" src="docs/branding/noos-readme-dark.png" width="1280">
</picture>

# PLAYMIND

[Leer en español](README.es.md)

Got some time and no idea what to play? PLAYMIND picks games from your library and explains why they might suit you today. Free and open source for Windows, created by **Noos de ElswynStudio**.

## Download

Get the **Windows x64 installer** or the **portable ZIP** from [GitHub Releases](https://github.com/OnlyNoos/PLAYMIND/releases/latest). The installer works without administrator privileges. For portable use, extract the entire ZIP and run `PLAYMIND.exe`.

PLAYMIND supports English and Spanish. The desktop app follows the Windows display language by default. When you run the browser version, it follows your browser’s language preferences. Unsupported languages fall back to English. Choose **Settings → App language** to override the automatic choice.

- **Pick a game** draws three cards based on your playtime, favorites, styles, and collections. Each card explains its recommendation.
- **Mood** adjusts the hand to your energy, available time, and who’s playing. **Play now** narrows it to games you can launch right away.
- **Library** brings together games found in supported launchers. Coverage depends on the platforms and data available on your PC.
- **Roulette** randomly chooses from games that match your profile and filters.

Your library, ratings, and cache are stored in `%LOCALAPPDATA%\PLAYMIND`. PLAYMIND queries public sources for game information and covers. Closing the window keeps the app in the system tray. To close it completely, right-click the card icon and select **Quit**.

## Run from source

Install Python 3.12 for Windows, then run `PLAYMIND.bat` from the repository. It opens the browser interface and starts an initial library scan.

```powershell
py -3.12 -m unittest discover -s prototype/tests
py -3.12 -m unittest discover -s spike/tests
```

The desktop build also requires Inno Setup 6. The build script installs the required Python packages and writes the desktop app to `build\dist\PLAYMIND` and the installer to `build\installer`.

```powershell
py -3.12 -m venv .venv
powershell -ExecutionPolicy Bypass -File build\build.ps1 -PythonPath .venv\Scripts\python.exe
```

See the [English developer guide](docs/DEVELOPMENT.en.md) for the architecture and translation workflow.

## Contribute

Use, adapt, and share the code under the [MIT License](LICENSE). When reporting a problem, include your PLAYMIND version, the affected launcher, and the steps to reproduce it. Pull requests are welcome.

**PLAYMIND © 2026 Noos de ElswynStudio.** [Third-party notices](THIRD_PARTY_NOTICES.md)

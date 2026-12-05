; PLAYMIND — instalador (Inno Setup 6). Lo compila build.ps1.
#define AppName "PLAYMIND"
#define AppVersion "0.8.0"
#define AppExe "PLAYMIND.exe"

[Setup]
AppId={{6E1F4C2A-9B7D-4E58-A1C3-5D2B8F7E9A10}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Noos de ElswynStudio
AppPublisherURL=https://github.com/OnlyNoos/PLAYMIND
AppSupportURL=https://github.com/OnlyNoos/PLAYMIND/issues
AppUpdatesURL=https://github.com/OnlyNoos/PLAYMIND/releases
AppComments=¿A qué jugamos hoy? Recomendaciones de tu propia biblioteca.
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=installer
OutputBaseFilename=PLAYMIND-Setup-{#AppVersion}
SetupIconFile=playmind-cartas.ico
UninstallDisplayIcon={app}\_internal\assets\playmind-cartas.ico
UninstallDisplayName={#AppName}
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
CloseApplications=yes
RestartApplications=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear un acceso directo en el escritorio"; GroupDescription: "Accesos directos:"
Name: "autostart"; Description: "Abrir PLAYMIND al iniciar Windows (se queda en la bandeja)"; GroupDescription: "Inicio:"; Flags: unchecked

[Files]
Source: "dist\PLAYMIND\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"; IconFilename: "{app}\_internal\assets\playmind-cartas.ico"; AppUserModelID: "Noos.PLAYMIND"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; IconFilename: "{app}\_internal\assets\playmind-cartas.ico"; AppUserModelID: "Noos.PLAYMIND"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "{#AppName}"; ValueData: """{app}\{#AppExe}"" --tray"; Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{app}\{#AppExe}"; Description: "Abrir PLAYMIND"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{cmd}"; Parameters: "/C taskkill /IM {#AppExe} /F"; Flags: runhidden; RunOnceId: "KillPlaymind"

; Tus datos (%LOCALAPPDATA%\PLAYMIND: biblioteca, opiniones, caché) NO se borran al desinstalar.

#define MyAppName "Bangla Animation Studio"
#define MyAppVersion GetEnv("APP_VERSION")
#define MyAppPublisher "JannaSoft"
#define MyAppExeName "BanglaAnimationStudio.exe"

[Setup]
AppId={{A5C3C6B9-56C2-4E65-9F8D-20A79B53E9D1}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\Bangla Animation Studio
DefaultGroupName={#MyAppName}
OutputDir=..\installer-output
OutputBaseFilename=BanglaAnimationStudio-Setup-{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64
UninstallDisplayIcon={app}\{#MyAppExeName}

[Files]
Source: "..\dist\BanglaAnimationStudio\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Bangla Animation Studio"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\Bangla Animation Studio"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional icons:"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch Bangla Animation Studio"; Flags: postinstall nowait skipifsilent

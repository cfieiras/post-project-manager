; Inno Setup script for Post Project Manager
#define AppTitle "Post Project Manager"
#ifndef AppVer
  #define AppVer "1.4.0"
#endif
#define AppAuthor "Cristian Fieiras"
#define AppWebsite "https://github.com/cfieiras/post-project-manager"
#define MainBinary "PostProjectManager.exe"

[Setup]
AppId={{D37F2184-7B32-416A-9184-4861876D8210}
AppName={#AppTitle}
AppVersion={#AppVer}
AppPublisher={#AppAuthor}
AppPublisherURL={#AppWebsite}
DefaultDirName={autopf}\{#AppTitle}
DefaultGroupName={#AppTitle}
DisableProgramGroupPage=yes
SourceDir=..
OutputDir=..\dist
OutputBaseFilename=PostProjectManager_v{#AppVer}_Setup
SetupIconFile=..\src\ui\icons\app_icon.ico
Compression=lzma2/normal
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional icons:"

[Files]
Source: "dist\portable\{#MainBinary}"; DestDir: "{app}"; Flags: ignoreversion
Source: "templates\*"; DestDir: "{app}\templates"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "src\ui\icons\*"; DestDir: "{app}\src\ui\icons"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppTitle}"; Filename: "{app}\{#MainBinary}"; IconFilename: "{app}\src\ui\icons\app_icon.ico"
Name: "{group}\Uninstall {#AppTitle}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppTitle}"; Filename: "{app}\{#MainBinary}"; IconFilename: "{app}\src\ui\icons\app_icon.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MainBinary}"; Description: "Launch {#AppTitle}"; Flags: nowait postinstall skipifsilent

; Inno Setup script: per-user install (no admin rights), Start-menu shortcut,
; silent-install support (/VERYSILENT) for IT departments.
#define AppName "GroundFlow Pro"
#define AppVersion "0.1.0"
#define AppPublisher "GroundFlow Pro (placeholder publisher)"

[Setup]
AppId={{0E1F490C-CCBC-410B-AAFB-0602F329CBE6}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist\installer
OutputBaseFilename=GroundFlowPro-Setup-{#AppVersion}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\GroundFlowPro.exe

[Files]
Source: "..\dist\GroundFlowPro\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\GroundFlowPro.exe"
Name: "{group}\Example project"; Filename: "{app}\GroundFlowPro.exe"; Parameters: "gui ""{app}\_internal\examples\sample.gfp.json"""
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\GroundFlowPro.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Run]
Filename: "{app}\GroundFlowPro.exe"; Description: "Launch {#AppName}"; Flags: nowait postinstall skipifsilent

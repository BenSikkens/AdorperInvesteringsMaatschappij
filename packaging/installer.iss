; Inno Setup script: wraps the PyInstaller one-folder build (dist\AI-mij) in AI-mij-Setup-<version>.exe.
; Build it with:  python scripts/build_installer.py   (Windows, needs Inno Setup 6.3 or newer)
; or directly:    iscc /DAppVersion=0.1.0 packaging\installer.iss
;
; Rules this script keeps (see docs/building.md):
;  - The install is per user (no administrator rights, nothing else to install).
;  - The user's data (prices.db, aexapp.log, settings.json in %APPDATA%\AexApp) is never part of
;    the install folder, so upgrading and reinstalling cannot touch it.
;  - Uninstalling keeps that data unless the user answers Yes to the question at the end.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define AppName "AI-mij"
#define AppFullName "Adorper Investerings Maatschappij"
#define AppExe "AI-mij.exe"
; The data folder name must equal APP_DIR_NAME in src\aexapp\paths.py (a test checks it). It
; keeps the old name, so the history of an existing installation is not lost.
#define DataFolder "AexApp"

[Setup]
; Fixed identity: a newer setup.exe recognises an installed copy and upgrades it in place.
AppId={{5B0E2C1A-7D4F-4E8B-9C36-AE0A11D0C7F2}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppFullName}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\dist\installer
OutputBaseFilename={#AppName}-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
; The small mark on the setup program; shortcuts and the uninstall entry take the program's icon.
SetupIconFile=..\src\aexapp\data\logo\AI-mij.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName} ({#AppFullName})
CloseApplications=yes
RestartApplications=no

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; Flags: unchecked

[InstallDelete]
; What the app was called before; an upgrade removes what still carries that name.
Type: files; Name: "{app}\AexApp.exe"
Type: files; Name: "{autoprograms}\AexApp.lnk"
Type: files; Name: "{autodesktop}\AexApp.lnk"

[Files]
Source: "..\dist\AI-mij\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Start {#AppName}"; Flags: nowait postinstall skipifsilent

[Code]
// After the program is removed, offer to remove the stored prices and settings as well.
// The answer defaults to No, and a silent uninstall never removes them.
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    DataDir := ExpandConstant('{userappdata}\{#DataFolder}');
    if DirExists(DataDir) and (not UninstallSilent) then
      if MsgBox('Also remove your stored prices, settings and log?' + #13#10 + #13#10 +
                DataDir + #13#10 + #13#10 +
                'Choose No to keep them, for example if you plan to install the app again.',
                mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
        DelTree(DataDir, True, True, True);
  end;
end;

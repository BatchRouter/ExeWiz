; Per-user installer for ExeWiz. Build with packaging/windows/package.ps1.
#ifndef Version
  #error Pass /DVersion=x.y.z
#endif
#ifndef Arch
  #define Arch "x64"
#endif
#ifndef NativeArch
  #define NativeArch "x64compatible"
#endif

#define ProgId "BatchRouter.ExeWiz.Package"
#define Capabilities "Software\BatchRouter\ExeWiz\Capabilities"

[Setup]
AppId={{6E0C7A52-3B1F-4C59-9E3A-5D2B8E7F0A11}
AppName=ExeWiz
AppVersion={#Version}
AppVerName=ExeWiz {#Version}
AppPublisher=BatchRouter
AppPublisherURL=https://github.com/BatchRouter/ExeWiz
AppSupportURL=https://github.com/BatchRouter/ExeWiz/issues
DefaultDirName={localappdata}\Programs\ExeWiz
DefaultGroupName=ExeWiz
DisableProgramGroupPage=yes
; Per-user: no administrator prompt, and the file association lives in HKCU like the app's own.
PrivilegesRequired=lowest
ArchitecturesAllowed={#NativeArch}
ArchitecturesInstallIn64BitMode={#NativeArch}
ChangesAssociations=yes
ChangesEnvironment=yes
OutputDir={#DistDir}
OutputBaseFilename=ExeWiz-{#Version}-windows-{#Arch}-setup
SetupIconFile={#SourceDir}\assets\exewiz.ico
UninstallDisplayIcon={app}\ExeWiz.exe
LicenseFile={#SourceDir}\LICENSE
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Tasks]
Name: desktopicon; Description: "Create a desktop shortcut"; Flags: unchecked
Name: associate; Description: "Run .ewz and .ewiz packages with a double-click"
Name: addtopath; Description: "Add the ewiz command to PATH"

[Files]
Source: "{#PayloadDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs

[Icons]
Name: "{userprograms}\ExeWiz"; Filename: "{app}\ExeWiz.exe"
Name: "{userdesktop}\ExeWiz"; Filename: "{app}\ExeWiz.exe"; Tasks: desktopicon

[Registry]
; Same ProgID and capability keys as ExeWiz's own "Register" button, so either side can remove them.
Root: HKCU; Subkey: "Software\Classes\{#ProgId}"; ValueType: string; ValueData: "ExeWiz package"; Flags: uninsdeletekey; Tasks: associate
Root: HKCU; Subkey: "Software\Classes\{#ProgId}\DefaultIcon"; ValueType: string; ValueData: """{app}\ExeWiz.exe"",0"; Tasks: associate
Root: HKCU; Subkey: "Software\Classes\{#ProgId}\shell\open\command"; ValueType: string; ValueData: """{app}\ExeWiz.exe"" ""%1"""; Tasks: associate
Root: HKCU; Subkey: "Software\Classes\.ewz"; ValueType: string; ValueData: "{#ProgId}"; Flags: uninsdeletevalue; Check: NoOtherDefault('.ewz'); Tasks: associate
Root: HKCU; Subkey: "Software\Classes\.ewiz"; ValueType: string; ValueData: "{#ProgId}"; Flags: uninsdeletevalue; Check: NoOtherDefault('.ewiz'); Tasks: associate
Root: HKCU; Subkey: "Software\Classes\.ewz\OpenWithProgids"; ValueType: string; ValueName: "{#ProgId}"; ValueData: ""; Flags: uninsdeletevalue; Tasks: associate
Root: HKCU; Subkey: "Software\Classes\.ewiz\OpenWithProgids"; ValueType: string; ValueName: "{#ProgId}"; ValueData: ""; Flags: uninsdeletevalue; Tasks: associate
Root: HKCU; Subkey: "{#Capabilities}"; ValueType: string; ValueName: "ApplicationName"; ValueData: "ExeWiz"; Flags: uninsdeletekey; Tasks: associate
Root: HKCU; Subkey: "{#Capabilities}"; ValueType: string; ValueName: "ApplicationDescription"; ValueData: "Run .ewz and .ewiz apps"; Tasks: associate
Root: HKCU; Subkey: "{#Capabilities}\FileAssociations"; ValueType: string; ValueName: ".ewz"; ValueData: "{#ProgId}"; Tasks: associate
Root: HKCU; Subkey: "{#Capabilities}\FileAssociations"; ValueType: string; ValueName: ".ewiz"; ValueData: "{#ProgId}"; Tasks: associate
Root: HKCU; Subkey: "Software\RegisteredApplications"; ValueType: string; ValueName: "ExeWiz"; ValueData: "{#Capabilities}"; Flags: uninsdeletevalue; Tasks: associate
Root: HKCU; Subkey: "Environment"; ValueType: expandsz; ValueName: "Path"; ValueData: "{olddata};{app}"; Check: NeedsPath; Tasks: addtopath

[Run]
Filename: "{app}\ExeWiz.exe"; Description: "Open the ExeWiz package tools"; Flags: nowait postinstall skipifsilent unchecked

[Code]
function NoOtherDefault(Suffix: String): Boolean;
var Current: String;
begin
  // Leave an existing default handler alone, as the app does; OpenWithProgids still lists ExeWiz.
  Result := True;
  if RegQueryStringValue(HKCR, Suffix, '', Current) then
    Result := (Current = '') or (Current = '{#ProgId}');
end;

function NeedsPath(): Boolean;
var Current: String;
begin
  if not RegQueryStringValue(HKCU, 'Environment', 'Path', Current) then
    Current := '';
  Result := Pos(';' + Uppercase(ExpandConstant('{app}')) + ';', ';' + Uppercase(Current) + ';') = 0;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var Current, Dir: String; P: Integer;
begin
  if CurUninstallStep <> usPostUninstall then Exit;
  if not RegQueryStringValue(HKCU, 'Environment', 'Path', Current) then Exit;
  Dir := ExpandConstant('{app}');
  P := Pos(';' + Uppercase(Dir) + ';', ';' + Uppercase(Current) + ';');
  if P = 0 then Exit;
  // P indexes the ';'-prefixed copy, so it points at the separator before the entry (or 1 at the start).
  if P = 1 then
    Delete(Current, 1, Length(Dir) + 1)
  else
    Delete(Current, P - 1, Length(Dir) + 1);
  RegWriteExpandStringValue(HKCU, 'Environment', 'Path', Current);
end;

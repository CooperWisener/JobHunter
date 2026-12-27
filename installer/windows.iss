; Makes JobHunter-Setup.exe from dist\JobHunter:  iscc installer\windows.iss
; It installs for one person, so it doesn't need an administrator.
#define Version GetEnv("JOBHUNTER_VERSION")
#if Version == ""
  #define Version "0.0.0"
#endif

[Setup]
; Keep this id the same forever. It's how a new version replaces the old one.
AppId={{7C0B0E5E-3E0C-4B7C-9A55-6B1D0D0A4F21}
AppName=JobHunter
AppVersion={#Version}
AppPublisher=JobHunter
AppPublisherURL=https://github.com/CooperWisener/JobHunter
DefaultDirName={autopf}\JobHunter
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=JobHunter-Setup
UninstallDisplayIcon={app}\JobHunter.exe
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
; JobHunter has no window for Windows to close, so it's asked to quit below.
CloseApplications=no

[Tasks]
Name: desktopicon; Description: "Add a desktop shortcut"; Flags: unchecked

[InstallDelete]
; Clear out the old version's parts. Personal details aren't kept here.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\JobHunter\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\JobHunter"; Filename: "{app}\JobHunter.exe"
Name: "{autodesktop}\JobHunter"; Filename: "{app}\JobHunter.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\JobHunter.exe"; Description: "Open JobHunter"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{app}\JobHunter.exe"; Parameters: "--quit"; RunOnceId: "Quit"

[Code]
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  Result := '';
  if FileExists(ExpandConstant('{app}\JobHunter.exe')) then
    if not Exec(ExpandConstant('{app}\JobHunter.exe'), '--quit', '', SW_HIDE, ewWaitUntilTerminated, Code) or (Code <> 0) then
      Result := 'JobHunter is still open. Choose Quit in JobHunter, then try again.';
end;

#ifndef InstallerId
  #define InstallerId "Perry11-anp.LifeOS.Windows"
#endif
#ifndef InstallerGroup
  #define InstallerGroup "LifeOS"
#endif

[Setup]
AppId={#InstallerId}
AppName=LifeOS
AppVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\LifeOS
DefaultGroupName={#InstallerGroup}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SetupIconFile=..\assets\lifeos.ico
WizardStyle=modern
UninstallDisplayName=LifeOS
UninstallDisplayIcon={app}\LifeOS.exe
OutputBaseFilename=LifeOS-Windows-x64-Setup
SolidCompression=yes
CloseApplications=yes
RestartApplications=no

[Files]
Source: "{#PayloadDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\LifeOS"; Filename: "{app}\LifeOS.exe"; WorkingDir: "{app}"

[Run]
Filename: "{app}\LifeOS.exe"; Description: "{cm:LaunchProgram,LifeOS}"; Flags: nowait postinstall skipifsilent

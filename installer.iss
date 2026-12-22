[Setup]
; AppId identifies the app for upgrades. Never change it.
AppId={{a06bbda3-7bb5-4064-b9c7-c72d347bfbb9}
AppName=osr2map
AppVersion=1.0.0
DefaultDirName={autopf}\osr2map
DefaultGroupName=osr2map
; installs for the current user, so no admin prompt
PrivilegesRequired=lowest
OutputDir=dist
OutputBaseFilename=osr2map-setup-1.0.0
UninstallDisplayIcon={app}\osr2map.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
#if FileExists(AddBackslash(SourcePath) + "icon.ico")
SetupIconFile=icon.ico
#endif

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "dist\osr2map.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\osr2map"; Filename: "{app}\osr2map.exe"
Name: "{autodesktop}\osr2map"; Filename: "{app}\osr2map.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\osr2map.exe"; Description: "Start osr2map"; Flags: nowait postinstall skipifsilent

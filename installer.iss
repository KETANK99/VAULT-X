[Setup]
AppId=VaultX.Desktop
AppName=VAULT X
AppVersion=1.0
DefaultDirName={localappdata}\Programs\VAULT X
DefaultGroupName=VAULT X
PrivilegesRequired=lowest
OutputDir=release
OutputBaseFilename=VAULT-X-Setup
SetupIconFile=app_icon.ico
Compression=lzma2
SolidCompression=yes
[Files]
Source: "dist\VAULT X\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
[Icons]
Name: "{autoprograms}\VAULT X"; Filename: "{app}\VAULT X.exe"
Name: "{autodesktop}\VAULT X"; Filename: "{app}\VAULT X.exe"
[Run]
Filename: "{app}\VAULT X.exe"; Description: "Launch VAULT X"; Flags: nowait postinstall skipifsilent

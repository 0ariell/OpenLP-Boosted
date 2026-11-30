[Setup]
AppId=OpenLPBoosted
AppName=OpenLP Boosted
AppVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\OpenLP Boosted
DefaultGroupName=OpenLP Boosted
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=OpenLP-Boosted-{#ReleaseTag}-Windows-x64-Setup
Compression=lzma2
WizardStyle=modern
LicenseFile=..\LICENSE
UninstallDisplayIcon={app}\OpenLP Boosted.exe

[Files]
Source: "..\dist\OpenLP Boosted\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\OpenLP Boosted"; Filename: "{app}\OpenLP Boosted.exe"

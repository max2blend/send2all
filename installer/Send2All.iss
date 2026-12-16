; Send2All Web Hub - Official Windows Installer & Uninstaller Script (Inno Setup 6)

#ifndef AppVersion
  #define AppVersion "2.3.0"
#endif

#ifndef PayloadDir
  #define PayloadDir "..\dist\Send2All"
#endif

#ifndef OutputDirPath
  #define OutputDirPath "..\dist"
#endif

#define MyAppName "Send2All"
#define MyAppPublisher "Send2All Team"
#define MyAppURL "https://github.com/max2blend/send2all"
#define MyAppExeName "Send2All.exe"

[Setup]
AppId={{7D9F2C4E-8B1A-4E63-9C52-A41B88E0F210}
AppName={#MyAppName}
AppVersion={#AppVersion}
AppVerName={#MyAppName} {#AppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=admin
OutputDir={#OutputDirPath}
OutputBaseFilename=Send2All-v{#AppVersion}-Setup
SetupIconFile=..\send2all\web\assets\icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName} {#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no
UsedUserAreasWarning=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "japanese"; MessagesFile: "compiler:Languages\Japanese.isl"
Name: "korean"; MessagesFile: "compiler:Languages\Korean.isl"
Name: "thai"; MessagesFile: "compiler:Languages\Thai.isl"

[Tasks]
Name: "desktopicon"; Description: "Create Send2All Desktop shortcut (Shortcut ngoai Desktop)"; GroupDescription: "Shortcuts:"; Flags: checkedonce
Name: "autostart"; Description: "Start Send2All automatically with Windows (Tu khoi chay cung Windows)"; GroupDescription: "Startup:"; Flags: unchecked
Name: "firewall"; Description: "Allow Send2All through Windows Firewall for LAN Wi-Fi sharing (TCP 53317 / UDP 53318)"; GroupDescription: "Network:"; Flags: checkedonce

[Files]
Source: "{#PayloadDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "Send2All"; ValueData: """{app}\{#MyAppExeName}"" --no-browser"; Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "netsh"; Parameters: "advfirewall firewall delete rule name=""Send2All Hub TCP"""; Flags: runhidden; Tasks: firewall
Filename: "netsh"; Parameters: "advfirewall firewall delete rule name=""Send2All Discovery UDP"""; Flags: runhidden; Tasks: firewall
Filename: "netsh"; Parameters: "advfirewall firewall add rule name=""Send2All Hub TCP"" dir=in action=allow protocol=TCP localport=53317"; Flags: runhidden; Tasks: firewall
Filename: "netsh"; Parameters: "advfirewall firewall add rule name=""Send2All Discovery UDP"" dir=in action=allow protocol=UDP localport=53318"; Flags: runhidden; Tasks: firewall
Filename: "{app}\{#MyAppExeName}"; Description: "Launch Send2All now (Mo Send2All ngay bay gio)"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "taskkill"; Parameters: "/F /IM {#MyAppExeName}"; Flags: runhidden; RunOnceId: "KillSend2All"
Filename: "netsh"; Parameters: "advfirewall firewall delete rule name=""Send2All Hub TCP"""; Flags: runhidden; RunOnceId: "DelFwTcp"
Filename: "netsh"; Parameters: "advfirewall firewall delete rule name=""Send2All Discovery UDP"""; Flags: runhidden; RunOnceId: "DelFwUdp"

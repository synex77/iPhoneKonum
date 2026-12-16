; iPhone Konum kurulum betigi (Inno Setup 6). Derleme: kurulum.bat
#define AppName "iPhone Konum"
#define AppVersion "1.2.0"
#define AppExe "iPhoneKonum.exe"
#ifndef SrcDir
  #define SrcDir "release\iPhoneKonum"
#endif

[Setup]
AppId={{6F1C2A7E-3B4D-4E8A-9C21-5A7B8D9E0F12}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=iPhone Konum
DefaultDirName={localappdata}\Programs\iPhoneKonum
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=installer
OutputBaseFilename=iPhoneKonum-Kurulum
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0

[Languages]
Name: "tr"; MessagesFile: "compiler:Languages\Turkish.isl"

[Tasks]
Name: "desktopicon"; Description: "Masaüstüne kısayol oluştur"; GroupDescription: "Ek kısayollar:"

[Files]
Source: "{#SrcDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "SUNUM.md"; DestDir: "{app}"; DestName: "Kullanim rehberi.txt"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\Kullanım rehberi"; Filename: "{app}\Kullanim rehberi.txt"
Name: "{group}\{#AppName} kaldır"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{#AppName} uygulamasını başlat"; Flags: nowait postinstall skipifsilent

[Code]
function AppleDriversInstalled(): Boolean;
begin
  { iTunes ya da Microsoft Store'daki "Apple Devices" uygulaması bu servisi kurar. }
  Result := RegKeyExists(HKLM, 'SYSTEM\CurrentControlSet\Services\Apple Mobile Device Service');
end;

procedure CurPageChanged(CurPageID: Integer);
var
  Code: Integer;
begin
  if (CurPageID = wpFinished) and (not AppleDriversInstalled()) and (not WizardSilent()) then
  begin
    if MsgBox('iPhone''u tanımak için Apple sürücüleri gerekiyor ve bu bilgisayarda bulunamadı.' + #13#10 + #13#10 +
              'Microsoft Store''dan ücretsiz "Apple Devices" uygulamasını kurman yeterli (iTunes da olur).' + #13#10 + #13#10 +
              'Microsoft Store şimdi açılsın mı?', mbConfirmation, MB_YESNO) = IDYES then
      ShellExec('open', 'ms-windows-store://pdp/?ProductId=9NP83LWLPZ9K', '', '', SW_SHOWNORMAL, ewNoWait, Code);
  end;
end;

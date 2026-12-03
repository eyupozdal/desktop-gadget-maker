; Masaüstü Gadget Oluşturucu - Windows kurulum sihirbazı (Inno Setup)
#ifndef MyAppVersion
  #define MyAppVersion "1.0.0"
#endif

[Setup]
AppId={{7E0A2C4B-5D1F-4F6A-8B93-2C6D9E4A1B57}
AppName=Masaüstü Gadget Oluşturucu
AppVersion={#MyAppVersion}
AppVerName=Masaüstü Gadget Oluşturucu {#MyAppVersion}
AppPublisher=Desktop Gadget Maker
DefaultDirName={autopf}\Desktop Gadget Maker
DefaultGroupName=Desktop Gadget Maker
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=installer_output
OutputBaseFilename=DesktopGadgetMaker-Setup
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\DesktopGadgetMaker.exe
UninstallDisplayName=Masaüstü Gadget Oluşturucu
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=no

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"

[Tasks]
Name: "desktopicon"; Description: "Masaüstüne kısayol oluştur"; GroupDescription: "Ek görevler:"; Flags: unchecked

[Files]
Source: "dist\DesktopGadgetMaker\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Masaüstü Gadget Oluşturucu"; Filename: "{app}\DesktopGadgetMaker.exe"
Name: "{autodesktop}\Masaüstü Gadget Oluşturucu"; Filename: "{app}\DesktopGadgetMaker.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\DesktopGadgetMaker.exe"; Description: "Gadget Oluşturucu'yu şimdi aç"; Flags: nowait postinstall skipifsilent

[Code]
procedure StopRunningApp();
var
  R: Integer;
begin
  { Arka planda (tepsi simgesiyle) çalışan kopya dosyaları kilitlemesin }
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM DesktopGadgetMaker.exe', '', SW_HIDE, ewWaitUntilTerminated, R);
end;

function InitializeSetup(): Boolean;
begin
  StopRunningApp();
  Result := True;
end;

function InitializeUninstall(): Boolean;
begin
  StopRunningApp();
  Result := True;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
    RegDeleteValue(HKEY_CURRENT_USER, 'Software\Microsoft\Windows\CurrentVersion\Run', 'DesktopGadgetMaker');
end;

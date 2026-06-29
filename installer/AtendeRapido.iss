#define MyAppName "Atende Rápido"
#define MyAppVersion "0.7.0"
#define MyAppPublisher "Atende Rápido"
#define MyAppExeName "AtendeRapido.exe"

[Setup]
AppId={{A0F81D99-87A5-4AA6-9C70-21C4763DDBA3}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\Atende Rapido
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=..\installer_output
OutputBaseFilename=AtendeRapido_Setup_v0.7.0
SetupIconFile=..\icons\icon.ico
Compression=lzma
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
UninstallDisplayIcon={app}\{#MyAppExeName}

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na Área de Trabalho"; GroupDescription: "Atalhos adicionais:"; Flags: unchecked
Name: "startup"; Description: "Iniciar o Atende Rápido junto com o Windows"; GroupDescription: "Opções adicionais:"; Flags: unchecked


; Importante:
; Em atualização/reinstalação por cima, o instalador atualiza apenas {app}.
; Ele não copia nem sobrescreve %APPDATA%\AtendeRapido\config.json
; nem %APPDATA%\AtendeRapido\ai_key.sec.
;
; Em desinstalação, os dados locais em %APPDATA%\AtendeRapido são removidos
; para apagar configurações e a API key protegida da máquina.

[Files]
Source: "..\dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\icons\icon.ico"; DestDir: "{app}\icons"; Flags: ignoreversion
Source: "..\icons\icon.png"; DestDir: "{app}\icons"; Flags: ignoreversion

[Registry]
; Opção do instalador. O app também permite ligar/desligar pela tela principal,
; salvando o estado no config.json e atualizando este mesmo registro do usuário.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "AtendeRapido"; ValueData: """{app}\{#MyAppExeName}"""; Tasks: startup

[UninstallDelete]
; Remove dados locais apenas no uninstall. Não afeta atualização por cima.
Type: files; Name: "{userappdata}\AtendeRapido\ai_key.sec"
Type: files; Name: "{userappdata}\AtendeRapido\config.json"
Type: files; Name: "{userappdata}\AtendeRapido\*.log"
Type: dirifempty; Name: "{userappdata}\AtendeRapido"

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\icons\icon.ico"
Name: "{group}\Desinstalar {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\icons\icon.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Abrir {#MyAppName}"; Flags: nowait postinstall skipifsilent

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
  begin
    RegDeleteValue(HKEY_CURRENT_USER, 'Software\Microsoft\Windows\CurrentVersion\Run', 'AtendeRapido');
  end;
end;

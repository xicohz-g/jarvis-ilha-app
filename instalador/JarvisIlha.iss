; Instalador do Jarvis Ilha. Monte a pasta "pacote" (app + runtime) e rode:
;   ISCC /DPacote=C:\caminho\pacote /DSaida=C:\caminho JarvisIlha.iss
; Instale as bibliotecas com PYTHONNOUSERSITE=1 e copie o sitecustomize.py para runtime\Lib\site-packages: sem isso o pip pula o que este PC já tem.
; Quem a pessoa vê é a tela de animado/ (montar.py), que guarda este instalador dentro dela e roda ele sem janela.
; /PROGRESSO=arquivo: escrevo ali de 0 a 1000 quanto já copiei.
; Por usuário, sem administrador. /TESTE=1 instala sem criar a tarefa do Windows nem mexer no Jarvis aberto.
#define Versao "3.9.1"
[Setup]
AppId={{7C3C0B7E-2B0E-4B7C-9B53-6A1E51A30D22}
AppName=Jarvis Ilha
AppVersion={#Versao}
AppPublisher=Gabriel Yamashita
AppPublisherURL=https://github.com/ferrreiraferreiro-commits/jarvis-ilha-app
AppCopyright=Criado por Gabriel Yamashita. Grátis, venda proibida.
DefaultDirName={localappdata}\Programs\Jarvis Ilha
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir={#Saida}
OutputBaseFilename=Instalar-Jarvis-Ilha
SetupIconFile={#Pacote}\app\icone.ico
UninstallDisplayIcon={app}\icone.ico
Compression=lzma2/normal
LZMANumBlockThreads=4
SolidCompression=no
WizardStyle=modern
CloseApplications=no

[Languages]
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[InstallDelete]
; em versões antigas as peças ficavam soltas na raiz; hoje ficam em jarvis\
Type: files; Name: "{app}\ajustar.py"
Type: files; Name: "{app}\aovivo.py"
Type: files; Name: "{app}\aprovador_mcp.py"
Type: files; Name: "{app}\celular_mao.py"
Type: files; Name: "{app}\celular_portao.py"
Type: files; Name: "{app}\celular_voz.py"
Type: files; Name: "{app}\cerebro.py"
Type: files; Name: "{app}\cerebros.py"
Type: files; Name: "{app}\claude_sessao.py"
Type: files; Name: "{app}\cofre.py"
Type: files; Name: "{app}\conexoes.py"
Type: files; Name: "{app}\contas.py"
Type: files; Name: "{app}\contas_web.py"
Type: files; Name: "{app}\dados.py"
Type: files; Name: "{app}\ecossistema.py"
Type: files; Name: "{app}\eu.py"
Type: files; Name: "{app}\executores.py"
Type: files; Name: "{app}\ferramentas.py"
Type: files; Name: "{app}\fila.py"
Type: files; Name: "{app}\funcoes.py"
Type: files; Name: "{app}\gerente.py"
Type: files; Name: "{app}\habilidades.py"
Type: files; Name: "{app}\ias.py"
Type: files; Name: "{app}\ias_web.py"
Type: files; Name: "{app}\iniciativa.py"
Type: files; Name: "{app}\ligacoes.py"
Type: files; Name: "{app}\maos.py"
Type: files; Name: "{app}\modelos_funcoes.py"
Type: files; Name: "{app}\navegador.py"
Type: files; Name: "{app}\notas.py"
Type: files; Name: "{app}\nucleo_cliente.py"
Type: files; Name: "{app}\onde.py"
Type: files; Name: "{app}\operador.py"
Type: files; Name: "{app}\orcamento.py"
Type: files; Name: "{app}\pipeline.py"
Type: files; Name: "{app}\politica.py"
Type: files; Name: "{app}\rapido.py"
Type: files; Name: "{app}\recursos.py"
Type: files; Name: "{app}\redator.py"
Type: files; Name: "{app}\registro.py"
Type: files; Name: "{app}\rosto.py"
Type: files; Name: "{app}\servidor.py"
Type: files; Name: "{app}\sistema.py"
Type: files; Name: "{app}\superficies.py"
Type: files; Name: "{app}\tunel.py"
Type: files; Name: "{app}\vez.py"
Type: files; Name: "{app}\visao.py"
Type: files; Name: "{app}\voz.py"

[Files]
Source: "{#Pacote}\runtime\*"; DestDir: "{app}\runtime"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "{#Pacote}\app\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Jarvis Ilha"; Filename: "{app}\runtime\pythonw.exe"; Parameters: """{app}\jarvis_ilha.py"""; WorkingDir: "{app}"; IconFilename: "{app}\icone.ico"; Check: not Teste
Name: "{autodesktop}\Jarvis Ilha"; Filename: "{app}\runtime\pythonw.exe"; Parameters: """{app}\jarvis_ilha.py"""; WorkingDir: "{app}"; IconFilename: "{app}\icone.ico"; Check: not Teste

[Run]
Filename: "{app}\runtime\python.exe"; Parameters: """{app}\instalacao.py"" depois"; WorkingDir: "{app}"; StatusMsg: "Trazendo os seus dados e ligando o Jarvis com o Windows..."; Flags: runhidden; Check: not Teste
Filename: "{app}\runtime\pythonw.exe"; Parameters: """{app}\jarvis_ilha.py"""; WorkingDir: "{app}"; Description: "Abrir o Jarvis agora"; Flags: postinstall nowait skipifsilent; Check: not Teste

[UninstallRun]
Filename: "{app}\runtime\python.exe"; Parameters: """{app}\instalacao.py"" tirar"; WorkingDir: "{app}"; Flags: runhidden; RunOnceId: "Tirar"; Check: not Teste

[Code]
function Teste: Boolean;
begin
  Result := FileExists(ExpandConstant('{app}\teste.txt')) or (ExpandConstant('{param:TESTE|0}') = '1');
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var R: Integer;
begin
  Result := '';
  if (not Teste) and FileExists(ExpandConstant('{app}\instalacao.py')) then
    Exec(ExpandConstant('{app}\runtime\python.exe'), '"' + ExpandConstant('{app}\instalacao.py') + '" parar', ExpandConstant('{app}'), SW_HIDE, ewWaitUntilTerminated, R);
end;

procedure CurInstallProgressChanged(Feito, Total: Integer);
var Arq: String;
begin
  Arq := ExpandConstant('{param:PROGRESSO|}');
  if (Arq <> '') and (Total > 0) then
    SaveStringToFile(Arq, IntToStr(Round(Feito * 1000.0 / Total)), False);
end;

// A pasta dos dados vem em /DADOS=. Fica escrita em onde.txt, e a anterior em onde-antes.txt para os dados irem junto.
procedure GravaOnde;
var Nova, Arq: String;
begin
  Nova := RemoveBackslashUnlessRoot(ExpandConstant('{param:DADOS|}'));
  if Nova = '' then Exit;
  ForceDirectories(ExpandConstant('{app}'));
  ForceDirectories(Nova);
  Arq := ExpandConstant('{app}\onde.txt');
  if FileExists(Arq) then
    CopyFile(Arq, ExpandConstant('{app}\onde-antes.txt'), False);
  SaveStringsToUTF8File(Arq, [Nova], False);
end;

procedure CurStepChanged(Passo: TSetupStep);
begin
  if Passo = ssInstall then GravaOnde;
  if (Passo = ssPostInstall) and Teste then
    SaveStringToFile(ExpandConstant('{app}\teste.txt'), 'instalado para teste', False);
end;

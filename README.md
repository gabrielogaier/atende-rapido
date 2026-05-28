# Atende Rápido

**Atende Rápido** é um aplicativo Windows para agilizar atendimentos por meio de textos prontos acionados por sequências digitadas.

A ideia é simples: o usuário digita uma sequência curta, como `q1`, `q2`, `q-` ou `qq`, e o aplicativo substitui automaticamente essa sequência pelo texto configurado.

O projeto foi criado para reduzir digitação repetitiva, evitar erros manuais, padronizar respostas e tornar o atendimento mais rápido sem depender de copiar e colar mensagens manualmente.

## Funcionalidades

- Substituição automática de sequências digitadas por textos prontos.
- Interface simples para cadastrar e editar atalhos.
- Botão único para **Ativar** ou **Desativar** a substituição.
- Salvamento de configurações em arquivo local.
- Carregamento de configurações já existentes.
- Validação de conflito entre sequências, evitando casos como `q1` e `q11`.
- Sugestões de sequências alternativas, como `q-`, `q=`, `q/`, `q.` e `qq`.
- Funcionamento em segundo plano.
- Ícone na bandeja do Windows ao minimizar.
- Encerramento pelo botão direito no ícone da bandeja.
- Trava de instância única para evitar múltiplos ícones/processos.
- Build com PyInstaller.
- Instalador com Inno Setup.

## Exemplo de uso

Com o aplicativo ativo, o usuário digita:

```text
q1
```

O aplicativo remove a sequência digitada e cola automaticamente o texto configurado, por exemplo:

```text
Olá, tudo bem? Meu nome é [SEU NOME] e vou te ajudar por aqui.
```

## Estrutura do projeto

```text
atende_rapido/
├── main.py
├── config.json
├── requirements.txt
├── requirements-build.txt
├── start_windows.bat
├── build_windows.bat
├── setup_windows.bat
├── clean_build.bat
├── icons/
│   ├── icon.png
│   └── icon.ico
├── installer/
│   └── AtendeRapido.iss
├── README_EXECUTAR.md
├── README_DEV.md
└── README_CORRECAO_BANDEJA.md
```

## Requisitos para desenvolvimento

- Windows 10 ou superior.
- Python 3.11 ou superior.
- Inno Setup 6, apenas para gerar o instalador.

## Como executar em modo desenvolvimento

Clone o repositório:

```bat
git clone https://github.com/gabrielogaier/atende-rapido.git
cd atende-rapido
```

Execute:

```bat
start_windows.bat
```

Esse script cria o ambiente virtual, instala as dependências e inicia o aplicativo.

## Como gerar o executável

Execute:

```bat
build_windows.bat
```

O executável será gerado em:

```text
dist\AtendeRapido.exe
```

## Como gerar o instalador

Após gerar o executável, execute:

```bat
setup_windows.bat
```

O instalador será gerado em:

```text
installer_output\AtendeRapido_Setup_v0.5.2.exe
```

## Sobre o Inno Setup

O script `setup_windows.bat` procura o Inno Setup nos principais locais de instalação:

```text
PATH
C:\Program Files (x86)\Inno Setup 6\ISCC.exe
C:\Program Files\Inno Setup 6\ISCC.exe
%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe
Registro do Windows
```

Isso permite funcionar tanto em instalações para todos os usuários quanto em instalações feitas apenas para o usuário atual.

## Configurações do usuário

Quando instalado, o aplicativo salva as configurações em:

```text
%APPDATA%\AtendeRapido\config.json
```

Isso evita problemas de permissão ao salvar arquivos dentro de `Program Files`.

## Bandeja do Windows

Ao clicar no botão `X`, o aplicativo não encerra imediatamente. Ele minimiza para a bandeja do Windows.

Para encerrar de verdade:

1. Clique com o botão direito no ícone da bandeja.
2. Clique em **Sair**.

A versão atual possui proteção contra múltiplas instâncias, evitando a criação de vários ícones na bandeja.

## Observação sobre os ícones no repositório

O projeto usa os arquivos:

```text
icons\icon.png
icons\icon.ico
```

Se os arquivos binários não estiverem presentes após clonar o repositório, gere-os a partir dos arquivos `.b64` disponíveis na pasta `icons` executando:

```bat
restore_icons.bat
```

## Status da versão

Versão atual: `v0.5.2`

Esta versão já permite testar o fluxo completo:

```text
editar textos → ativar app → digitar sequência → substituir por texto pronto → gerar build → gerar setup
```

## Próximas melhorias possíveis

- Salvar automaticamente ao aplicar alterações.
- Melhorar a experiência de criação de novos atalhos.
- Adicionar importação/exportação de configurações.
- Criar tela de primeiro uso.
- Adicionar opção para iniciar com o Windows.
- Adicionar assinatura do instalador em versões futuras.

## Licença

Projeto público criado para validação e evolução de uma ferramenta simples de produtividade para atendimento.

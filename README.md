# Atende Rápido

**Atende Rápido** é um aplicativo Windows para acelerar a escrita em atendimentos, e-mails, chats, sistemas internos e outros campos de texto. O usuário digita uma sequência curta, como `q1`, e o aplicativo substitui automaticamente pelo texto configurado.

A versão atual também inclui um painel de IA opcional para criar, corrigir, resumir, reescrever ou responder textos com provedores configuráveis como OpenAI, Claude/Anthropic, OpenRouter, Groq, Ollama local ou endpoint personalizado compatível.

## Principais recursos

- Substituição automática de sequências digitadas por textos prontos.
- Cadastro e edição dos textos pela interface do aplicativo.
- Funcionamento em segundo plano com ícone na bandeja do Windows.
- Proteção contra múltiplas instâncias abertas ao mesmo tempo.
- Opção para iniciar junto com o Windows.
- Painel flutuante de IA com atalhos configuráveis.
- Leitura textual da janela ativa, quando o aplicativo em uso expõe conteúdo por acessibilidade.
- API key protegida localmente e nunca exibida após salvar.
- Suporte a provedores OpenAI, Claude/Anthropic e APIs compatíveis.
- Build com PyInstaller e instalador com Inno Setup.

## Exemplo de uso

Com o Atende Rápido ativo, o usuário digita:

```text
q1
```

O aplicativo substitui a sequência pelo texto configurado, por exemplo:

```text
Olá, tudo bem? Meu nome é [SEU NOME] e vou te ajudar por aqui.
```

## IA integrada

A IA é opcional. Quando configurada, o usuário pode abrir um painel flutuante para trabalhar sobre um texto selecionado, uma mensagem, uma conversa ou o conteúdo textual da janela ativa.

Ações disponíveis incluem:

- responder mensagem;
- responder conversa;
- reescrever;
- corrigir;
- resumir;
- expandir;
- criar texto;
- executar uma instrução personalizada.

A resposta gerada aparece no painel para revisão. O Atende Rápido não envia mensagens automaticamente: o usuário continua no controle do texto final.

## Segurança da API key

A chave da API não é salva no `config.json` e não é exibida novamente depois de cadastrada. No Windows, o aplicativo usa proteção local via DPAPI quando disponível.

Arquivos locais usados pelo aplicativo instalado:

```text
%APPDATA%\AtendeRapido\config.json
%APPDATA%\AtendeRapido\ai_key.sec
```

Em atualizações por cima, esses arquivos são preservados. Na desinstalação pelo instalador, as configurações locais, logs e a chave protegida são removidos.

Observação: em redes corporativas com inspeção HTTPS/TLS, a infraestrutura da própria empresa pode analisar o tráfego de saída para o provedor de IA.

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
├── restore_icons.bat
├── icons/
│   ├── icon.ico.b64
│   └── icon.png.b64
├── installer/
│   └── AtendeRapido.iss
├── LICENSE
└── README.md
```

Os arquivos binários `icons/icon.ico` e `icons/icon.png` não ficam versionados. Eles são restaurados localmente a partir dos arquivos `.b64`.

## Requisitos para desenvolvimento

- Windows 10 ou superior.
- Python 3.11 ou superior.
- Inno Setup 6, apenas para gerar o instalador.

## Como executar em desenvolvimento

```bat
git clone https://github.com/gabrielogaier/atende-rapido.git
cd atende-rapido
start_windows.bat
```

O script cria o ambiente virtual, instala as dependências e inicia o aplicativo.

## Restaurar ícones

O repositório mantém os ícones em Base64 para evitar versionar binários. Para restaurar os arquivos locais:

```bat
restore_icons.bat
```

Os scripts de build e setup também tentam restaurar os ícones automaticamente quando necessário.

## Gerar executável

```bat
build_windows.bat
```

Resultado esperado:

```text
dist\AtendeRapido.exe
```

## Gerar instalador

```bat
setup_windows.bat
```

Resultado esperado:

```text
installer_output\AtendeRapido_Setup_v0.7.0.exe
```

## Publicação no GitHub

Antes de commitar, confira se os arquivos binários gerados localmente não serão enviados:

```bat
git status
git diff
```

Os arquivos abaixo devem continuar fora do versionamento:

```text
icons/icon.ico
icons/icon.png
build/
dist/
installer_output/
.venv/
```

## How Codex and GPT-5.6 were used

Codex and GPT-5.6 were used throughout the development of Atende Rápido as collaborative engineering tools.

Codex assisted with:

- analyzing the existing Python codebase;
- planning and implementing new features in phases;
- improving the Windows desktop architecture;
- reviewing text expansion and keyboard automation logic;
- integrating configurable AI providers;
- improving local API key protection;
- creating build and installer scripts;
- documenting the project and preparing the public repository.

GPT-5.6 was used to:

- refine the product concept and user experience;
- design the AI-assisted writing actions;
- evaluate human-in-the-loop safeguards;
- improve prompts used for rewriting, correcting, summarizing, and responding;
- identify edge cases in desktop automation;
- assist with debugging and technical documentation.

The final implementation, testing, product decisions, and review of generated changes were performed by the project author. AI-generated suggestions were reviewed and adapted before being included in the application.

## Licença

Este projeto está licenciado sob a licença MIT. Consulte o arquivo `LICENSE`.

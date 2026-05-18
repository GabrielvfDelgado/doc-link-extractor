# Feature Specification: Mapeador e Extrator de Links de Documentação (doc-link-extractor)

**Feature Branch**: `001-extract-doc-links`  
**Created**: 2026-05-18  
**Status**: Draft  
**Input**: User description: "Atue como um Engenheiro de Software Sênior especialista em Python e Web Scraping. Vamos iniciar o desenvolvimento do projeto 'doc-link-extractor' utilizando a abordagem de Vibe Coding baseada neste arquivo de especificação. Nosso objetivo é criar um script em Python que acesse uma URL de documentação e extraia TODOS os links contidos nela, mapeando de forma organizada: os links dos menus de navegação, os links do corpo do texto e os links de vídeos (como YouTube, Vimeo ou tags <video>). Siga estritamente as diretrizes abaixo..."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Extração de links estáticos e conversão para URLs absolutas (Priority: P1)

Como desenvolvedor ou analista de documentação, quero fornecer a URL de uma documentação HTML estática para extrair de forma estruturada todos os links de menus, textos e vídeos, com todas as referências relativas convertidas para URLs absolutas.

**Why this priority**: Esta é a funcionalidade principal (MVP) que entrega valor imediato ao extrair e mapear os links de documentações padrão sem dependência de ambientes complexos ou renderização pesada de JavaScript.

**Independent Test**: Pode ser testado executando o script `main.py` passando a URL de uma página de teste estática contendo links no menu, no corpo do texto e referências de vídeo, e verificando se o arquivo `links_extraidos.json` é gerado contendo todas as seções mapeadas e com as URLs absolutas corretas.

**Acceptance Scenarios**:

1. **Given** que o script é executado com uma URL de documentação estática válida, **When** o processo de extração for concluído, **Then** um arquivo `links_extraidos.json` deve ser criado no diretório raiz contendo os campos `"url_alvo"`, `"menu_links"`, `"text_links"` e `"video_links"`.
2. **Given** que a documentação contém links relativos como `/docs/intro` ou `../api/setup`, **When** o script extrair esses links, **Then** eles devem ser convertidos automaticamente para URLs absolutas completas contendo o protocolo e o domínio da URL de origem.

---

### User Story 2 - Identificação inteligente de seções de página (Priority: P2)

Como usuário do script, quero que o extrator diferencie corretamente links que pertencem ao menu de navegação daqueles que pertencem ao corpo do texto principal, mesmo que a documentação use diferentes padrões de tags HTML.

**Why this priority**: A utilidade principal da ferramenta é a categorização estruturada dos links. Se o menu e o corpo de texto forem misturados, a utilidade de análise e mapeamento é reduzida.

**Independent Test**: Pode ser validado submetendo uma página de documentação estruturada com tags semânticas `<nav>`, `<aside>` ou classes comuns (como `menu`, `sidebar`, `navigation`) e verificando se os links presentes nesses contêineres são mapeados estritamente na seção `"menu_links"`, enquanto links dentro de `<p>`, `<table>`, `<ul>` e `<ol>` do corpo principal vão para `"text_links"`.

**Acceptance Scenarios**:

1. **Given** uma página com tags semânticas `<nav>` e `<aside>` com links, **When** o extrator processar a página, **Then** todos esses links devem ser inseridos na lista `"menu_links"` e nenhum deles deve estar presente na lista `"text_links"`.
2. **Given** uma página sem tags semânticas `<nav>` mas que possui classes CSS como `menu`, `sidebar` ou `navigation`, **When** o extrator processar a página, **Then** ele deve identificar esses blocos de forma inteligente e classificar seus links as `"menu_links"`.

---

### User Story 3 - Detecção de embeds e referências de Vídeo (Priority: P3)

Como analista, quero identificar todos os recursos de vídeo incorporados ou referenciados na documentação (como players do YouTube, Vimeo ou tags `<video>` nativas) para garantir que toda a mídia de treinamento seja catalogada.

**Why this priority**: A documentação moderna frequentemente incorpora mídias em vídeo. Mapear esses recursos permite auditorias completas de mídia rica na documentação.

**Independent Test**: Pode ser testado processando uma página de documentação com um iframe apontando para o YouTube/Vimeo e uma tag `<video>` local, e garantindo que essas URLs sejam catalogadas sob a lista `"video_links"`.

**Acceptance Scenarios**:

1. **Given** uma página de documentação contendo um iframe do YouTube ou do Vimeo, **When** o extrator executar, **Then** as URLs desses embeds devem ser adicionadas a `"video_links"`.
2. **Given** uma página contendo uma tag HTML5 `<video>` com tags `<source src="...">` ou atributo `src`, **When** o extrator executar, **Then** as URLs absolutas dessas fontes de mídia devem ser adicionadas a `"video_links"`.

---

### Edge Cases

- **Links Quebrados ou Timeout de Rede**: Se a URL alvo estiver inacessível, demorar para responder ou retornar erro HTTP (ex: 404, 500), o script deve capturar o erro graciosamente e exibir uma mensagem de erro clara no console sem falhar com traceback, sem salvar o arquivo JSON incompleto.
- **Páginas Renderizadas via JavaScript (SPA)**: Se a página contiver apenas uma div raiz (`<div id="app">` ou `<div id="root">`) e o conteúdo for carregado dinamicamente via JS, a extração simples via `BeautifulSoup` + `requests` pode retornar um JSON vazio de links. O sistema deve emitir um aviso inteligente caso nenhum link de menu ou texto seja encontrado, sugerindo o uso de um motor dinâmico.
- **Links vazios ou âncoras locais**: Links com atributos `href="#"`, `href="javascript:void(0)"` ou apenas âncoras locais dentro da mesma página (ex: `#section-1`) devem ser descartados ou tratados apropriadamente para não poluir o JSON.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O script MUST aceitar a URL alvo como argumento de linha de comando ou via prompt de entrada interativo no script principal `main.py`.
- **FR-002**: O módulo de extração MUST separar a lógica de requisição HTTP e parsing HTML em uma classe ou funções reutilizáveis no arquivo `extractor.py` (ou `scraper.py`).
- **FR-003**: O extrator MUST identificar links de menus analisando tags semânticas como `<nav>`, `<aside>`, `<header>` ou elementos contendo classes/IDs com padrões textuais de menu (como `"menu"`, `"sidebar"`, `"nav"`, `"navigation"`, `"navbar"`, `"aside"`).
- **FR-004**: O extrator MUST classificar links de corpo de texto principal analisando tags `<article>`, `<main>`, `<div id="content">`, ou tags de bloco comuns como `<p>`, `<table>`, `<ul>`, `<ol>`, `<section>` que não estejam contidas dentro dos blocos identificados como menu.
- **FR-005**: O extrator MUST catalogar links de vídeo analisando tags `<iframe>` contendo no atributo `src` domínios de vídeo comuns (como `youtube.com`, `youtu.be`, `vimeo.com`), tags `<video>` com seus atributos/fontes de `src`, ou links simples `<a>` que apontem diretamente para extensões de arquivo de vídeo comuns (como `.mp4`, `.webm`, `.avi`, `.mov`).
- **FR-006**: O extrator MUST tratar links relativos, concatenando-os com a URL base da página principal utilizando a biblioteca nativa `urllib.parse.urljoin` para garantir a geração de URLs absolutas válidas.
- **FR-007**: O script MUST exportar os dados capturados e salvá-los no formato JSON no arquivo `links_extraidos.json` localizado na pasta raiz do projeto.
- **FR-008**: O script MUST validar o formato da URL fornecida pelo usuário antes de iniciar a requisição HTTP.

### Key Entities

- **Scraper / Extractor**: Módulo responsável por fazer a requisição HTTP, instanciar o parseador HTML (BeautifulSoup), e aplicar as regras de seleção de elementos DOM para extração e classificação de links.
- **Extraídos (JSON)**: Estrutura de dados serializada contendo os campos `"url_alvo"`, `"menu_links"`, `"text_links"` e `"video_links"`, que serve como o artefato final produzido.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A execução do script `main.py` com uma URL estática válida deve ser concluída em menos de 5 segundos sob conexões de internet padrão.
- **SC-002**: O arquivo `links_extraidos.json` gerado deve estar em formato JSON válido e conter 100% dos links da página alvo classificados sem duplicatas nas mesmas listas.
- **SC-003**: 100% dos links relativos mapeados no arquivo JSON de saída devem ser resolvidos para URLs absolutas funcionais e navegáveis.

## Assumptions

- **A-001**: O script padrão usará `requests` e `BeautifulSoup4` para máxima eficiência e leveza, assumindo que a documentação alvo é renderizada principalmente no servidor (HTML estático).
- **A-002**: As tags semânticas `<nav>` e `<aside>` ou classes de menu comuns cobrem mais de 90% das estruturas de menus de documentações web modernas.
- **A-003**: O ambiente virtual Python (.venv) será criado e ativado no Windows (PowerShell) para isolamento do escopo de dependências.

# 🌐 Documentation Link Extractor (doc-link-extractor)

[![Python Version](https://img.shields.io/badge/python-3.8%2B-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Tests Status](https://img.shields.io/badge/tests-passing-brightgreen.svg)](#-executando-os-testes)

Um utilitário CLI modular, rápido e premium em Python para acessar URLs de documentações técnicas e extrair, resolver e categorizar **TODOS** os links contidos na página.

O script analisa a estrutura do DOM HTML e separa de forma inteligente os links em três categorias disjuntas e estruturadas:
1. **Links de Menus de Navegação** (`menu_links`): Links contidos em `<nav>`, `<aside>`, `<header>` ou contêineres identificados com heurísticas de classes/IDs.
2. **Links do Corpo de Texto** (`text_links`): Links contextuais contidos no conteúdo principal da documentação (parágrafos, tabelas, seções, etc.).
3. **Mídias e Vídeos** (`video_links`): Embeds do YouTube, Vimeo, tags de vídeo HTML5 (`<video>`, `<source>`) ou links diretos para arquivos de mídia (`.mp4`, `.webm`, etc.).

---

## ✨ Recursos Principais

* **Suporte Avançado a SPAs (React Router, Remix, Next.js & Nuxt)**: Mapeia de forma inovadora e ultra rápida árvores de navegação inteiras contidas em scripts de hidratação JSON e contexts na base do DOM.
* **Resolução Absoluta e Robusta**: Converte automaticamente todos os links relativos (`./intro.html`, `/docs/install`, `../api`) em URLs absolutas funcionais utilizando a URL base da documentação.
* **Agrupamento por Temas Automático**: Classifica de forma inteligente os links de navegação por temas principais (ex: `integrations`, `access-control`, `developer-portal`) diretamente na estrutura JSON de saída (`grouped_by_theme`).
* **Filtragem Temática Inteligente**: Permite focar a varredura e os relatórios em um único tema da documentação (ex: extrair e consolidar apenas recursos pertencentes ao tema `integrations`).
* **Varredura Recursiva (Deep Scan)**: Modo de busca profunda concorrente de alta performance (`ThreadPoolExecutor`) que acessa todas as subpáginas de menu mapeadas para consolidar e unificar todos os links de texto e vídeos de subpáginas.
* **Foco em Mídia e Vídeo**: Captura de forma isolada referências de vídeos locais e incorporados (YouTube, Vimeo, tags nativas HTML5).
* **Desduplicação e Ordenação**: Todos os links são desduplicados e ordenados alfabeticamente para uma leitura organizada.
* **Interface CLI Premium**: Console colorido e interativo com feedback de progresso em tempo real.
* **Saída Estruturada**: Grava automaticamente os resultados em um arquivo `links_extraidos.json` na raiz do projeto.

---

## 🛠️ Requisitos e Instalação

### Pré-requisitos
* Python 3.8 ou superior instalado no seu sistema.

### Configuração do Ambiente

1. Clone o repositório ou navegue até a pasta do projeto:
   ```bash
   cd doc-link-extractor
   ```

2. Crie um ambiente virtual (`.venv`):
   ```powershell
   python -m venv .venv
   ```

3. Ative o ambiente virtual (no Windows PowerShell):
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```

4. Instale as dependências leves e modernas:
   ```powershell
   pip install requests beautifulsoup4
   ```

---

## 🚀 Como Utilizar

Você pode rodar a ferramenta passando a URL alvo como argumento de linha de comando ou de forma interativa.

### Modo Padrão (Página Única)
Passe a URL da documentação diretamente como parâmetro:
```powershell
python main.py "https://docs.sensedia.com/pt-BR/docs/integrations"
```

### Modo de Filtragem por Tema (`--filter` / `-f`)
Extraia e salve apenas links pertencentes a um tema específico da documentação (ex: `integrations`):
```powershell
python main.py "https://docs.sensedia.com/pt-BR/docs/integrations" --filter integrations
```

### Modo de Varredura Recursiva Profunda (`--recursive` / `-r`)
Acessa concorrentemente todas as subpáginas de menu identificadas para buscar e consolidar todos os links de texto e vídeo:
```powershell
python main.py "https://docs.sensedia.com/pt-BR/docs/integrations" --recursive
```

### Combinação Premium: Filtragem + Varredura Profunda
Realiza a busca profunda de todas as subpáginas de menu, mas foca e consolida apenas o conteúdo do tema desejado (ex: o tema `integrations` completo da Sensedia):
```powershell
python main.py "https://docs.sensedia.com/pt-BR/docs/integrations" -f integrations -r
```

### Modo Interativo
Basta rodar o comando principal e a CLI solicitará as informações:
```powershell
python main.py
```

### 📄 Exemplo de Arquivo de Saída (`links_extraidos.json`)
```json
{
  "url_alvo": "https://docs.sensedia.com/pt-BR/docs/integrations",
  "menu_links": [
    "https://docs.sensedia.com/docs/integrations/integrations-about-integrations",
    "https://docs.sensedia.com/docs/integrations/integrations-architecture"
  ],
  "text_links": [
    "https://camel.apache.org/components/4.14.x/index.html",
    "https://www.enterpriseintegrationpatterns.com/patterns/messaging/toc.html"
  ],
  "video_links": [],
  "grouped_by_theme": {
    "integrations": [
      "https://docs.sensedia.com/docs/integrations/integrations-about-integrations",
      "https://docs.sensedia.com/docs/integrations/integrations-architecture"
    ]
  }
}
```

---

## 🧪 Executando os Testes

O projeto vem com uma suíte de testes unitários abrangente com **12 testes unitários** que validam todas as regras de negócios, SPAs e crawling simulado.

Para rodar todos os testes unitários de forma automática:
```powershell
python -m unittest discover -s tests
```

---

## 📂 Estrutura do Projeto

O projeto adota uma arquitetura limpa, modular e altamente testável:

```text
doc-link-extractor/
│
├── main.py              # Ponto de entrada CLI (argumentos, interatividade, logs e gravação JSON)
├── extractor.py         # Núcleo da lógica (requests, BeautifulSoup, heurísticas de menu e vídeos)
│
├── tests/
│   ├── __init__.py      # Inicializador da suíte de testes
│   └── test_extractor.py# Testes unitários de validação, US1, US2 e US3
│
└── links_extraidos.json # Resultados estruturados exportados após a varredura
```

*Nota: Todas as especificações técnicas, checklists de garantia de qualidade e tarefas detalhadas do Spec Kit residem na pasta gitignorada `/specs/` para manter a integridade e privacidade do repositório remoto.*

---

## 📝 Licença

Este projeto está licenciado sob a licença MIT - consulte o arquivo LICENSE para obter mais detalhes.

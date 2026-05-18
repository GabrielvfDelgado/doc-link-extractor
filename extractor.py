import re
import json
import concurrent.futures
from urllib.parse import urlparse, urljoin
from typing import List, Dict, Set
import requests
from bs4 import BeautifulSoup

class DocLinkExtractorError(Exception):
    """Classe base para exceções do Extrator de Links."""
    pass

class InvalidURLError(DocLinkExtractorError):
    """Exceção lançada quando a URL fornecida é malformada ou inválida."""
    pass

class FetchError(DocLinkExtractorError):
    """Exceção lançada quando ocorre um erro ao buscar o conteúdo HTML da URL."""
    pass

def is_valid_url(url: str) -> bool:
    """
    Valida se a string fornecida é uma URL HTTP/HTTPS bem-formada.
    
    Args:
        url (str): URL a ser validada.
        
    Returns:
        bool: True se for válida, False caso contrário.
    """
    try:
        parsed = urlparse(url)
        return all([parsed.scheme in ('http', 'https'), parsed.netloc])
    except Exception:
        return False

def is_inside_menu(element) -> bool:
    """
    Verifica se um elemento DOM está contido dentro de um contêiner de menu de navegação.
    
    Analisa tags semânticas (<nav>, <aside>, <header>) e heurísticas de IDs/classes CSS.
    """
    current = element.parent
    while current is not None:
        if current.name in ("nav", "aside", "header"):
            return True
            
        container_id = current.get("id")
        if container_id and any(term in container_id.lower() for term in ("menu", "sidebar", "nav", "navigation", "navbar")):
            return True
            
        classes = current.get("class")
        if classes:
            for cls in classes:
                if any(term in cls.lower() for term in ("menu", "sidebar", "nav", "navigation", "navbar")):
                    return True
        current = current.parent
    return False

VIDEO_EXTENSIONS = (".mp4", ".webm", ".mov", ".avi", ".ogg", ".ogv", ".flv", ".mkv", ".m4v", ".3gp")

def is_video_link(url: str) -> bool:
    """Verifica se uma URL aponta para um arquivo de vídeo analisando a extensão do arquivo."""
    try:
        parsed = urlparse(url)
        path = parsed.path.lower()
        return any(path.endswith(ext) for ext in VIDEO_EXTENSIONS)
    except Exception:
        return False

def extract_from_hydration_scripts(soup: BeautifulSoup, target_url: str) -> Set[str]:
    """
    Identifica e extrai caminhos/URLs de scripts de hidratação de Single Page Applications (SPA)
    como Remix, React Router v7, Next.js (__NEXT_DATA__) ou Nuxt.
    """
    extracted_urls: Set[str] = set()
    
    # 1. Scripts padrão de dados JSON (Next.js, etc.)
    for script in soup.find_all("script", type="application/json"):
        content = script.string or ""
        if not content.strip():
            continue
        try:
            data = json.loads(content)
            def recurse(obj):
                if isinstance(obj, str):
                    if obj.startswith("/") or obj.startswith("http"):
                        extracted_urls.add(obj)
                    match = re.match(r'^[a-zA-Z0-9_\-]+-docs/(.+)$', obj)
                    if match:
                        extracted_urls.add(f"/docs/{match.group(1)}")
                elif isinstance(obj, list):
                    for item in obj:
                        recurse(item)
                elif isinstance(obj, dict):
                    for k, v in obj.items():
                        recurse(k)
                        recurse(v)
            recurse(data)
        except Exception:
            pass

    # 2. Scripts de contexto de roteadores JS (React Router v7 / Remix)
    for script in soup.find_all("script"):
        content = script.string or ""
        if not content:
            continue
        if "__reactRouterContext" in content:
            matches = re.finditer(r'enqueue\("(.+?)"\);', content)
            for m in matches:
                escaped_json = m.group(1)
                try:
                    decoded_string = json.loads(f'"{escaped_json}"')
                    parsed_data = json.loads(decoded_string)
                    def recurse(obj):
                        if isinstance(obj, str):
                            if obj.startswith("/") or obj.startswith("http"):
                                extracted_urls.add(obj)
                            match = re.match(r'^[a-zA-Z0-9_\-]+-docs/(.+)$', obj)
                            if match:
                                extracted_urls.add(f"/docs/{match.group(1)}")
                        elif isinstance(obj, list):
                            for item in obj:
                                recurse(item)
                        elif isinstance(obj, dict):
                            for k, v in obj.items():
                                recurse(k)
                                recurse(v)
                    recurse(parsed_data)
                except Exception:
                    pass

    # Resolvendo caminhos para URLs absolutas desduplicadas
    resolved_urls: Set[str] = set()
    for path in extracted_urls:
        if path.startswith("javascript:") or path.startswith("#") or not path.strip():
            continue
        try:
            absolute_url = urljoin(target_url, path)
            parsed_abs = urlparse(absolute_url)
            clean_url = parsed_abs._replace(fragment="").geturl()
            if parsed_abs.scheme in ("http", "https"):
                resolved_urls.add(clean_url)
        except Exception:
            pass
            
    return resolved_urls

class DocLinkExtractor:
    """Classe responsável por buscar, analisar e categorizar links de documentação."""
    
    def __init__(self, target_url: str, timeout: int = 10, filter_theme: str = None, recursive: bool = False, max_workers: int = 10):
        """
        Inicializa o extrator com a URL alvo.
        
        Args:
            target_url (str): URL completa da página de documentação.
            timeout (int): Tempo limite para requisições HTTP em segundos.
            filter_theme (str): Tema opcional para filtrar os resultados obtidos.
            recursive (bool): Se verdadeiro, rastreia recursivamente subpáginas do menu.
            max_workers (int): Número máximo de threads concorrentes para a varredura recursiva.
            
        Raises:
            InvalidURLError: Se a URL fornecida não for válida.
        """
        if not is_valid_url(target_url):
            raise InvalidURLError(f"A URL fornecida é inválida ou não utiliza HTTP/HTTPS: '{target_url}'")
            
        self.target_url = target_url
        self.timeout = timeout
        self.filter_theme = filter_theme.strip().lower() if filter_theme else None
        self.recursive = recursive
        self.max_workers = max_workers
        self.html_content = ""

    def _get_link_theme(self, url: str) -> str:
        """
        Extrai o tema da URL identificando o primeiro segmento significativo do caminho.
        Se a URL contiver '/docs/something/other', o tema é 'something'.
        Caso contrário, o tema é o primeiro segmento após o host, ou 'geral' se vazio.
        """
        try:
            parsed = urlparse(url)
            # Evitar classificar o domínio principal ou caminhos vazios
            if not parsed.path or parsed.path == "/":
                return "geral"
                
            # Tratamento de docs/
            if "docs/" in parsed.path:
                parts = parsed.path.split("docs/", 1)[1].strip("/").split("/")
                if parts and parts[0]:
                    return parts[0].lower()
            
            # Caso geral
            path_strip = parsed.path.strip("/")
            parts = path_strip.split("/")
            if parts and parts[0]:
                return parts[0].lower()
                
            return "geral"
        except Exception:
            return "geral"

    def _is_external_link(self, url: str) -> bool:
        """
        Verifica se a URL pertence a um domínio externo ao da URL alvo.
        """
        try:
            target_host = urlparse(self.target_url).netloc.lower()
            url_host = urlparse(url).netloc.lower()
            return target_host != url_host
        except Exception:
            return True

    def _is_soft_404(self, soup: BeautifulSoup) -> bool:
        """
        Detecta se o conteúdo HTML parsed representa um soft 404 (página com erro 404 mas status 200).
        """
        try:
            title_text = soup.title.string.lower() if soup.title and soup.title.string else ""
            if "page not found" in title_text or "página não encontrada" in title_text or "404" in title_text:
                return True
                
            for h1 in soup.find_all("h1"):
                h1_text = h1.text.strip().lower()
                if h1_text == "404" or "page not found" in h1_text or "página não encontrada" in h1_text:
                    return True
                    
            for h2 in soup.find_all("h2"):
                h2_text = h2.text.strip().lower()
                if "page not found" in h2_text or "página não encontrada" in h2_text:
                    return True
        except Exception:
            pass
        return False

    def _extract_markdown_content(self, soup: BeautifulSoup) -> str:
        """
        Extrai o texto útil estruturado em Markdown da página, convertendo títulos,
        listas e blocos de código, ignorando elementos de navegação redundantes.
        """
        try:
            content_soup = BeautifulSoup(str(soup), "html.parser")
            
            # Remover tags irrelevantes para o conteúdo
            for tag in content_soup(["script", "style", "nav", "aside", "header", "footer", "iframe", "noscript"]):
                tag.decompose()
                
            # Procurar container principal
            main_el = (
                content_soup.find("main") or 
                content_soup.find("article") or 
                content_soup.find(class_=re.compile(r"content|body|main", re.I))
            )
            if not main_el:
                main_el = content_soup.body or content_soup
                
            lines = []
            for el in main_el.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "code", "pre"]):
                text = el.text.strip()
                if not text:
                    continue
                # Se for código dentro de um pre, evitamos duplicar quando processarmos a tag code
                if el.name == "code" and el.parent.name == "pre":
                    continue
                    
                if el.name.startswith("h"):
                    try:
                        level = int(el.name[1])
                    except ValueError:
                        level = 1
                    lines.append(f"\n{'#' * level} {text}\n")
                elif el.name == "pre" or el.name == "code":
                    lines.append(f"\n```\n{text}\n```\n")
                elif el.name == "li":
                    lines.append(f"* {text}")
                else:
                    lines.append(f"\n{text}\n")
                    
            return "\n".join(lines).strip()
        except Exception:
            return ""

    def fetch_html(self) -> str:
        """
        Realiza a busca do HTML na URL alvo de forma síncrona.
        
        Returns:
            str: Conteúdo HTML bruto da página.
            
        Raises:
            FetchError: Se ocorrer qualquer falha na requisição de rede ou se for um soft 404.
        """
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        try:
            response = requests.get(self.target_url, headers=headers, timeout=self.timeout)
            response.raise_for_status()
            
            # Checar Soft 404 no HTML principal
            soup = BeautifulSoup(response.text, "html.parser")
            if self._is_soft_404(soup):
                raise FetchError(f"A URL alvo retornou um soft 404 (Página Não Encontrada): '{self.target_url}'")
                
            self.html_content = response.text
            return self.html_content
        except requests.RequestException as e:
            raise FetchError(f"Falha de conexão com a URL '{self.target_url}': {str(e)}")

    def _crawl_subpage(self, url: str, session: requests.Session):
        """Busca uma subpágina e extrai seus links de texto e vídeo de forma eficiente."""
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        sub_text_links: Set[str] = set()
        sub_video_links: Set[str] = set()
        try:
            response = session.get(url, headers=headers, timeout=self.timeout)
            status_code = response.status_code
            if status_code != 200:
                return status_code, sub_text_links, sub_video_links, ""
            
            soup = BeautifulSoup(response.text, "html.parser")
            if self._is_soft_404(soup):
                return 404, sub_text_links, sub_video_links, ""
            
            # 1. Iframe videos
            for iframe in soup.find_all("iframe", src=True):
                src = iframe["src"].strip()
                if src and not src.startswith("javascript:") and not src.startswith("#"):
                    if any(domain in src.lower() for domain in ("youtube.com", "youtu.be", "vimeo.com")):
                        try:
                            abs_url = urljoin(url, src)
                            sub_video_links.add(urlparse(abs_url)._replace(fragment="").geturl())
                        except Exception:
                            pass
                            
            # 2. Native videos
            for video in soup.find_all("video"):
                video_src = video.get("src")
                if video_src:
                    src = video_src.strip()
                    if src and not src.startswith("javascript:") and not src.startswith("#"):
                        try:
                            abs_url = urljoin(url, src)
                            sub_video_links.add(urlparse(abs_url)._replace(fragment="").geturl())
                        except Exception:
                            pass
                for source in video.find_all("source", src=True):
                    src = source["src"].strip()
                    if src and not src.startswith("javascript:") and not src.startswith("#"):
                        try:
                            abs_url = urljoin(url, src)
                            sub_video_links.add(urlparse(abs_url)._replace(fragment="").geturl())
                        except Exception:
                            pass

            # 3. Anchors <a>
            for anchor in soup.find_all("a", href=True):
                href = anchor["href"].strip()
                if not href or href.startswith("javascript:") or href.startswith("#"):
                    continue
                try:
                    abs_url = urljoin(url, href)
                    parsed_abs = urlparse(abs_url)
                    clean_url = parsed_abs._replace(fragment="").geturl()
                    if parsed_abs.scheme in ("http", "https"):
                        if is_video_link(clean_url):
                            sub_video_links.add(clean_url)
                        elif not is_inside_menu(anchor):
                            sub_text_links.add(clean_url)
                except Exception:
                    pass
            
            sub_md = self._extract_markdown_content(soup)
            return 200, sub_text_links, sub_video_links, sub_md
        except Exception:
            return 500, sub_text_links, sub_video_links, ""

    def extract(self) -> Dict[str, List[str]]:
        """
        Analisa o HTML coletado, extrai, resolve e categoriza todos os links.
        
        Returns:
            Dict[str, List[str]]: Dicionário mapeando categorias para listas de URLs desduplicadas e ordenadas.
        """
        if not self.html_content:
            return {
                "url_alvo": self.target_url,
                "menu_links": [],
                "text_links": [],
                "video_links": [],
                "grouped_by_theme": {}
            }

        soup = BeautifulSoup(self.html_content, "html.parser")
        
        # Guardaremos os links extraídos em sets para garantir desduplicação
        menu_links: Set[str] = set()
        text_links: Set[str] = set()
        video_links: Set[str] = set()
        
        # 1. Extração geral de links de hidratação SPA se disponíveis
        try:
            hydration_links = extract_from_hydration_scripts(soup, self.target_url)
            for link in hydration_links:
                menu_links.add(link)
        except Exception:
            pass
        
        # 2. Extrair iframes de vídeo (US3)
        for iframe in soup.find_all("iframe", src=True):
            src = iframe["src"].strip()
            if not src or src.startswith("javascript:") or src.startswith("#"):
                continue
            if any(domain in src.lower() for domain in ("youtube.com", "youtu.be", "vimeo.com")):
                try:
                    absolute_url = urljoin(self.target_url, src)
                    parsed_abs = urlparse(absolute_url)
                    clean_url = parsed_abs._replace(fragment="").geturl()
                    video_links.add(clean_url)
                except Exception:
                    continue

        # 3. Extrair tags <video> (US3)
        for video in soup.find_all("video"):
            # Caso 3a: src no próprio elemento <video>
            video_src = video.get("src")
            if video_src:
                src = video_src.strip()
                if src and not src.startswith("javascript:") and not src.startswith("#"):
                    try:
                        absolute_url = urljoin(self.target_url, src)
                        parsed_abs = urlparse(absolute_url)
                        clean_url = parsed_abs._replace(fragment="").geturl()
                        video_links.add(clean_url)
                    except Exception:
                        pass
            
            # Caso 3b: tags <source> aninhadas
            for source in video.find_all("source", src=True):
                src = source["src"].strip()
                if not src or src.startswith("javascript:") or src.startswith("#"):
                    continue
                try:
                    absolute_url = urljoin(self.target_url, src)
                    parsed_abs = urlparse(absolute_url)
                    clean_url = parsed_abs._replace(fragment="").geturl()
                    video_links.add(clean_url)
                except Exception:
                    continue
        
        # 4. Extração geral de links <a> (US1, US2 & US3 - Classificação semântica e de vídeo)
        for anchor in soup.find_all("a", href=True):
            href = anchor["href"].strip()
            
            # Descartar links javascript, vazios ou âncoras locais puras
            if not href or href.startswith("javascript:") or href.startswith("#"):
                continue
                
            # Resolver URL relativa para absoluta
            try:
                absolute_url = urljoin(self.target_url, href)
                # Limpar fragmentos de âncora (#) do link final
                parsed_abs = urlparse(absolute_url)
                clean_url = parsed_abs._replace(fragment="").geturl()
                
                # Validar se o esquema final é http ou https
                if parsed_abs.scheme in ("http", "https"):
                    # Se for link de vídeo direto, classifica nos vídeos (US3)
                    if is_video_link(clean_url):
                        video_links.add(clean_url)
                    # Classificação inteligente de seções de página (US2)
                    elif is_inside_menu(anchor):
                        menu_links.add(clean_url)
                    else:
                        text_links.add(clean_url)
            except Exception:
                continue

        # Limpar menu_links de qualquer link que foi classificado como vídeo
        menu_links = menu_links - video_links
        text_links = text_links - video_links - menu_links

        # 5. Se recursivo estiver ativo, rastreia todas as subpáginas de menu identificadas concorrentemente
        if self.recursive:
            # Filtrar páginas a rastrear (apenas do tema selecionado, se aplicável, e evitar a página principal)
            to_crawl = list(menu_links)
            if self.filter_theme:
                to_crawl = [lnk for lnk in to_crawl if self._get_link_theme(lnk) == self.filter_theme]
            
            # Remover a própria página principal para evitar retrabalho infinito
            parsed_tgt = urlparse(self.target_url)
            clean_tgt = parsed_tgt._replace(fragment="").geturl()
            to_crawl = [lnk for lnk in to_crawl if urlparse(lnk)._replace(fragment="").geturl() != clean_tgt]
            
            if to_crawl:
                import sys
                total = len(to_crawl)
                completed = 0
                
                sys.stderr.write(f"\n[INFO] Rastreamento recursivo (Deep Scan) iniciado para {total} subpáginas...\n")
                sys.stderr.flush()
                
        # Coleta de conteúdo Markdown compilado para o NotebookLM
        compiled_contents: Dict[str, str] = {}
        clean_tgt = urlparse(self.target_url)._replace(fragment="").geturl()
        main_md = self._extract_markdown_content(soup)
        if main_md:
            compiled_contents[clean_tgt] = main_md

        # 5. Se recursivo estiver ativo, rastreia todas as subpáginas de menu identificadas concorrentemente
        if self.recursive:
            # Filtrar páginas a rastrear (apenas do tema selecionado, se aplicável, e evitar a página principal)
            to_crawl = list(menu_links)
            if self.filter_theme:
                to_crawl = [lnk for lnk in to_crawl if self._get_link_theme(lnk) == self.filter_theme]
            
            # Remover a própria página principal para evitar retrabalho infinito
            to_crawl = [lnk for lnk in to_crawl if urlparse(lnk)._replace(fragment="").geturl() != clean_tgt]
            
            if to_crawl:
                import sys
                total = len(to_crawl)
                completed = 0
                
                sys.stderr.write(f"\n[INFO] Rastreamento recursivo (Deep Scan) iniciado para {total} subpáginas...\n")
                sys.stderr.flush()
                
                session = requests.Session()
                with concurrent.futures.ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                    # Enviar tarefas
                    future_to_url = {executor.submit(self._crawl_subpage, url, session): url for url in to_crawl}
                    for future in concurrent.futures.as_completed(future_to_url):
                        url = future_to_url[future]
                        completed += 1
                        sys.stderr.write(f"\r[INFO] Progresso: {completed}/{total} subpáginas rastreadas...")
                        sys.stderr.flush()
                        try:
                            status_code, sub_texts, sub_videos, sub_md = future.result()
                            if status_code == 404:
                                menu_links.discard(url)
                            else:
                                text_links.update(sub_texts)
                                video_links.update(sub_videos)
                                if sub_md:
                                    compiled_contents[url] = sub_md
                        except Exception:
                            pass
                sys.stderr.write("\n[OK] Rastreamento recursivo concluído com sucesso!\n")
                sys.stderr.flush()

        # Limpeza pós-crawling concorrente
        menu_links = menu_links - video_links
        text_links = text_links - video_links - menu_links

        # 6. Criar agrupamento por temas
        grouped: Dict[str, List[str]] = {}
        for link in menu_links:
            theme = self._get_link_theme(link)
            if theme not in grouped:
                grouped[theme] = []
            grouped[theme].append(link)
            
        # Ordenar cada lista de tema
        for theme in list(grouped.keys()):
            grouped[theme] = sorted(list(set(grouped[theme])))

        # 7. Aplicar filtragem de tema se filter_theme estiver ativo
        if self.filter_theme:
            menu_links = {lnk for lnk in menu_links if self._get_link_theme(lnk) == self.filter_theme}
            text_links = {
                lnk for lnk in text_links 
                if self._is_external_link(lnk) or self._get_link_theme(lnk) == self.filter_theme
            }
            video_links = {
                lnk for lnk in video_links 
                if self._is_external_link(lnk) or self._get_link_theme(lnk) == self.filter_theme
            }
            grouped = {self.filter_theme: grouped.get(self.filter_theme, [])} if self.filter_theme in grouped else {}
            
            # Filtrar conteúdos compilados pelo tema
            compiled_contents = {
                u: md for u, md in compiled_contents.items()
                if self._get_link_theme(u) == self.filter_theme
            }

        # 8. Compilar todos os conteúdos Markdown estruturados
        markdown_parts = []
        if clean_tgt in compiled_contents:
            markdown_parts.append(f"# PÁGINA: {clean_tgt}\n---\n{compiled_contents[clean_tgt]}\n")
            
        for url in sorted(compiled_contents.keys()):
            if url == clean_tgt:
                continue
            markdown_parts.append(f"# PÁGINA: {url}\n---\n{compiled_contents[url]}\n")
            
        compiled_markdown = "\n---\n\n".join(markdown_parts)

        return {
            "url_alvo": self.target_url,
            "menu_links": sorted(list(menu_links)),
            "text_links": sorted(list(text_links)),
            "video_links": sorted(list(video_links)),
            "grouped_by_theme": grouped,
            "compiled_markdown": compiled_markdown
        }





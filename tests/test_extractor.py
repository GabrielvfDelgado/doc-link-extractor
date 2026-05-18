import unittest
from unittest.mock import patch, MagicMock
import requests
from extractor import DocLinkExtractor, InvalidURLError, FetchError, is_valid_url

class TestDocLinkExtractorFoundational(unittest.TestCase):
    """Testes unitários para a validação de URLs e exceções básicas."""

    def test_url_validation(self):
        self.assertTrue(is_valid_url("http://example.com"))
        self.assertTrue(is_valid_url("https://example.com/docs/index.html"))
        self.assertFalse(is_valid_url("ftp://example.com"))
        self.assertFalse(is_valid_url("invalid-url"))
        self.assertFalse(is_valid_url(""))

    def test_constructor_raises_invalid_url(self):
        with self.assertRaises(InvalidURLError):
            DocLinkExtractor("invalid_url")

    @patch("requests.get")
    def test_fetch_html_success(self, mock_get):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = "<html><body>Test Content</body></html>"
        mock_get.return_value = mock_response

        extractor = DocLinkExtractor("https://example.com")
        html = extractor.fetch_html()
        
        self.assertEqual(html, "<html><body>Test Content</body></html>")
        mock_get.assert_called_once_with(
            "https://example.com",
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"},
            timeout=10
        )

    @patch("requests.get")
    def test_fetch_html_raises_fetch_error(self, mock_get):
        mock_get.side_effect = requests.RequestException("Connection error")
        extractor = DocLinkExtractor("https://example.com")
        
        with self.assertRaises(FetchError):
            extractor.fetch_html()

class TestDocLinkExtractorUS1(unittest.TestCase):
    """Testes unitários para a User Story 1 (Extração Básica de Links e URLs Absolutas)."""

    def test_url_resolution(self):
        # HTML fictício contendo links relativos e absolutos
        html_content = """
        <html>
            <body>
                <a href="/docs/intro.html">Link Relativo Raiz</a>
                <a href="./install.html">Link Relativo Direto</a>
                <a href="../api/index.html">Link Relativo Pai</a>
                <a href="https://externo.com/api">Link Absoluto</a>
                <a href="#topo">Âncora Interna</a>
                <a href="javascript:void(0)">JavaScript Link</a>
                <a href="">Link Vazio</a>
            </body>
        </html>
        """
        
        extractor = DocLinkExtractor("https://example.com/site/page.html")
        extractor.html_content = html_content
        
        result = extractor.extract()
        
        # Como no US1 ainda não implementamos categorização inteligente de menu/texto,
        # vamos testar se os links resolvidos aparecem na lista geral de links.
        # Por simplicidade, vamos verificar se todas as URLs extraídas e resolvidas estão corretas.
        all_links = result["menu_links"] + result["text_links"] + result["video_links"]
        
        # Links esperados resolvidos absolutamente
        expected_links = [
            "https://example.com/docs/intro.html",     # /docs/intro.html -> https://example.com/docs/intro.html
            "https://example.com/site/install.html",   # ./install.html -> https://example.com/site/install.html
            "https://example.com/api/index.html",      # ../api/index.html -> https://example.com/api/index.html
            "https://externo.com/api"                  # https://externo.com/api -> https://externo.com/api
        ]
        
        for link in expected_links:
            self.assertIn(link, all_links)
            
        # Âncoras puras, javascript: e links vazios não devem ser inclusos ou devem ser limpos
        self.assertNotIn("https://example.com/site/page.html#topo", all_links)
        self.assertNotIn("javascript:void(0)", all_links)

class TestDocLinkExtractorUS2(unittest.TestCase):
    """Testes unitários para a User Story 2 (Identificação inteligente de Menus vs Textos)."""

    def test_menu_vs_text_categorization(self):
        html_content = """
        <html>
            <body>
                <header>
                    <a href="/home.html">Home do Header</a>
                </header>
                <nav id="sidebar-menu">
                    <a href="/page1.html">Link do Nav Sidebar</a>
                    <a href="/page2.html">Link do Nav Sidebar 2</a>
                </nav>
                <aside class="left-aside">
                    <a href="/page3.html">Link do Aside</a>
                </aside>
                <div class="menu-container">
                    <a href="/page4.html">Link da Div Menu</a>
                </div>
                <div class="sidebar">
                    <a href="/page5.html">Link da Div Sidebar</a>
                </div>
                <main id="content">
                    <p>
                        Este é um parágrafo com um <a href="/article.html">Link de Texto Principal</a>.
                    </p>
                    <nav class="inner-nav">
                        <a href="/nested-nav.html">Nav Aninhado em Main</a>
                    </nav>
                    <table>
                        <tr>
                            <td><a href="/table-link.html">Link da Tabela</a></td>
                        </tr>
                    </table>
                </main>
                <footer>
                    <a href="/privacy.html">Política de Privacidade</a>
                </footer>
            </body>
        </html>
        """
        
        extractor = DocLinkExtractor("https://example.com/index.html")
        extractor.html_content = html_content
        
        result = extractor.extract()
        
        # Esperado nos Menus (nav, aside, header, classes menu/sidebar/nav e descendentes destes)
        expected_menus = [
            "https://example.com/home.html",
            "https://example.com/page1.html",
            "https://example.com/page2.html",
            "https://example.com/page3.html",
            "https://example.com/page4.html",
            "https://example.com/page5.html",
            "https://example.com/nested-nav.html"  # Nav aninhada dentro de main ainda é nav!
        ]
        
        # Esperado no Texto (main, p, table, footer, etc. fora de menus)
        expected_texts = [
            "https://example.com/article.html",
            "https://example.com/table-link.html",
            "https://example.com/privacy.html"
        ]
        
        for menu in expected_menus:
            self.assertIn(menu, result["menu_links"])
            self.assertNotIn(menu, result["text_links"])
            
        for text in expected_texts:
            self.assertIn(text, result["text_links"])
            self.assertNotIn(text, result["menu_links"])

class TestDocLinkExtractorUS3(unittest.TestCase):
    """Testes unitários para a User Story 3 (Mapeamento de Embeds e Referências de Vídeo)."""

    def test_video_detection(self):
        html_content = """
        <html>
            <body>
                <main>
                    <p>Veja nosso vídeo institucional:</p>
                    <iframe src="https://www.youtube.com/embed/dQw4w9WgXcQ" width="560" height="315"></iframe>
                    <iframe src="https://player.vimeo.com/video/89123" width="560" height="315"></iframe>
                    
                    <p>Vídeo hospedado localmente:</p>
                    <video width="320" height="240" controls>
                        <source src="/media/promo.mp4" type="video/mp4">
                        <source src="/media/promo.webm" type="video/webm">
                        Seu navegador não suporta a tag video.
                    </video>
                    
                    <video src="/media/direct.mov" autoplay></video>
                    
                    <p>Links diretos para download de vídeo:</p>
                    <a href="/downloads/tutorial_passo1.mp4">Baixar Tutorial</a>
                    <a href="/downloads/tutorial_passo2.webm">Baixar Vídeo 2</a>
                    <a href="https://site-externo.com/demo.avi">Link Externo AVI</a>
                    
                    <p>Um link normal de texto que não deve ir para vídeos:</p>
                    <a href="/downloads/tutorial_passo1.pdf">Baixar PDF</a>
                </main>
            </body>
        </html>
        """
        
        extractor = DocLinkExtractor("https://example.com/site/page.html")
        extractor.html_content = html_content
        
        result = extractor.extract()
        
        # Esperado nos Vídeos
        expected_videos = [
            "https://www.youtube.com/embed/dQw4w9WgXcQ",
            "https://player.vimeo.com/video/89123",
            "https://example.com/media/promo.mp4",
            "https://example.com/media/promo.webm",
            "https://example.com/media/direct.mov",
            "https://example.com/downloads/tutorial_passo1.mp4",
            "https://example.com/downloads/tutorial_passo2.webm",
            "https://site-externo.com/demo.avi"
        ]
        
        # Esperado no Texto Normal
        expected_texts = [
            "https://example.com/downloads/tutorial_passo1.pdf"
        ]
        
        for video in expected_videos:
            self.assertIn(video, result["video_links"])
            self.assertNotIn(video, result["text_links"])
            self.assertNotIn(video, result["menu_links"])
            
        for text in expected_texts:
            self.assertIn(text, result["text_links"])
            self.assertNotIn(text, result["video_links"])

class TestDocLinkExtractorSPAHydration(unittest.TestCase):
    """Testes unitários para a extração de links de Single Page Applications (SPA) via scripts de hidratação."""

    def test_react_router_remix_extraction(self):
        # HTML simulando o payload de streaming do React Router / Remix
        html_content = """
        <html>
            <body>
                <script>
                    window.__reactRouterContext = {};
                    window.__reactRouterContext.streamController = {
                        enqueue: function(str) {}
                    };
                    window.__reactRouterContext.streamController.enqueue("[{\\"absolutePath\\":\\"my-docs/intro\\",\\"title\\":\\"Intro\\"},{\\"absolutePath\\":\\"my-docs/advanced/security\\",\\"title\\":\\"Security\\"}]");
                </script>
            </body>
        </html>
        """
        extractor = DocLinkExtractor("https://example.com/site/page.html")
        extractor.html_content = html_content
        
        result = extractor.extract()
        
        expected_menu_links = [
            "https://example.com/docs/intro",
            "https://example.com/docs/advanced/security"
        ]
        
        for link in expected_menu_links:
            self.assertIn(link, result["menu_links"])

    def test_next_js_json_extraction(self):
        # HTML simulando o script de dados __NEXT_DATA__ do Next.js
        html_content = """
        <html>
            <body>
                <script id="__NEXT_DATA__" type="application/json">
                    {
                        "props": {
                            "pageProps": {
                                "navigation": [
                                    {
                                        "title": "Getting Started",
                                        "path": "/docs/getting-started"
                                    },
                                    {
                                        "title": "API Reference",
                                        "path": "/docs/api-reference"
                                    }
                                ]
                            }
                        }
                    }
                </script>
            </body>
        </html>
        """
        extractor = DocLinkExtractor("https://example.com/site/page.html")
        extractor.html_content = html_content
        
        result = extractor.extract()
        
        expected_menu_links = [
            "https://example.com/docs/getting-started",
            "https://example.com/docs/api-reference"
        ]
        
        for link in expected_menu_links:
            self.assertIn(link, result["menu_links"])

class TestDocLinkExtractorThemeAndRecursive(unittest.TestCase):
    """Testes unitários para o agrupamento/filtragem por temas e varredura recursiva."""

    def test_theme_detection(self):
        extractor = DocLinkExtractor("https://example.com")
        self.assertEqual(extractor._get_link_theme("https://example.com/docs/integrations/intro"), "integrations")
        self.assertEqual(extractor._get_link_theme("https://example.com/docs/access-control/users"), "access-control")
        self.assertEqual(extractor._get_link_theme("https://example.com/privacy"), "privacy")
        self.assertEqual(extractor._get_link_theme("https://example.com/"), "geral")

    def test_theme_grouping_and_filtering(self):
        html_content = """
        <html>
            <body>
                <nav>
                    <a href="/docs/integrations/intro">Integrations Intro</a>
                    <a href="/docs/access-control/users">Access Users</a>
                </nav>
            </body>
        </html>
        """
        # Teste 1: Sem filtro - Deve agrupar ambos os temas
        extractor = DocLinkExtractor("https://example.com")
        extractor.html_content = html_content
        result = extractor.extract()
        
        self.assertIn("integrations", result["grouped_by_theme"])
        self.assertIn("access-control", result["grouped_by_theme"])
        self.assertEqual(result["grouped_by_theme"]["integrations"], ["https://example.com/docs/integrations/intro"])
        self.assertEqual(result["grouped_by_theme"]["access-control"], ["https://example.com/docs/access-control/users"])

        # Teste 2: Com filtro 'integrations' - Deve retornar apenas 'integrations'
        extractor_filtered = DocLinkExtractor("https://example.com", filter_theme="integrations")
        extractor_filtered.html_content = html_content
        result_filtered = extractor_filtered.extract()
        
        self.assertEqual(result_filtered["menu_links"], ["https://example.com/docs/integrations/intro"])
        self.assertIn("integrations", result_filtered["grouped_by_theme"])
        self.assertNotIn("access-control", result_filtered["grouped_by_theme"])

    @patch("requests.Session")
    def test_recursive_deep_scan(self, mock_session_class):
        # Configurar mock session e respostas de rede simétricas
        mock_session = MagicMock()
        mock_session_class.return_value = mock_session
        
        # Simular a página principal contendo o menu lateral
        main_html = """
        <html>
            <body>
                <nav>
                    <a href="/docs/integrations/arch">Arquitetura de Integrações</a>
                </nav>
            </body>
        </html>
        """
        
        # Simular a subpágina contendo links de texto específicos no corpo
        subpage_html = """
        <html>
            <body>
                <main>
                    <p>Veja os links de texto:</p>
                    <a href="https://externo.com/recurso">Link Textual de Recurso</a>
                </main>
            </body>
        </html>
        """
        
        # Configurar comportamento do session.get
        def mock_get(url, **kwargs):
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            if "arch" in url:
                mock_resp.text = subpage_html
            else:
                mock_resp.text = main_html
            return mock_resp
            
        mock_session.get.side_effect = mock_get
        
        # Inicializar extrator com recursão ligada
        extractor = DocLinkExtractor("https://example.com/docs/integrations", recursive=True)
        extractor.html_content = main_html
        
        result = extractor.extract()
        
        # O link do menu deve estar listado
        self.assertIn("https://example.com/docs/integrations/arch", result["menu_links"])
        # O link da subpágina deve ter sido extraído e consolidado no text_links recursivamente!
        self.assertIn("https://externo.com/recurso", result["text_links"])

    @patch("requests.Session")
    def test_recursive_scan_discards_404(self, mock_session_class):
        mock_session = MagicMock()
        mock_session_class.return_value = mock_session
        
        main_html = """
        <html>
            <body>
                <nav>
                    <a href="/docs/integrations/broken-page">Broken Page Link</a>
                    <a href="/docs/integrations/good-page">Good Page Link</a>
                </nav>
            </body>
        </html>
        """
        
        def mock_get(url, **kwargs):
            mock_resp = MagicMock()
            if "broken-page" in url:
                mock_resp.status_code = 404
            else:
                mock_resp.status_code = 200
                mock_resp.text = "<html><body>Good page body</body></html>"
            return mock_resp
            
        mock_session.get.side_effect = mock_get
        
        extractor = DocLinkExtractor("https://example.com/docs/integrations", recursive=True)
        extractor.html_content = main_html
        result = extractor.extract()
        
        # O link com 404 deve ter sido DESCARTADO
        self.assertNotIn("https://example.com/docs/integrations/broken-page", result["menu_links"])
        # O link com 200 deve estar LISTADO
        self.assertIn("https://example.com/docs/integrations/good-page", result["menu_links"])

    def test_filter_keeps_external_links(self):
        html_content = """
        <html>
            <body>
                <nav>
                    <a href="/docs/integrations/intro">Integrations Intro</a>
                </nav>
                <main>
                    <a href="https://camel.apache.org/manual/index.html">External Manual Link</a>
                    <a href="/docs/access-control/users">Internal Wrong Theme Link</a>
                </main>
            </body>
        </html>
        """
        extractor = DocLinkExtractor("https://example.com/docs/integrations", filter_theme="integrations")
        extractor.html_content = html_content
        result = extractor.extract()
        
        # O link de menu com o tema integrations deve estar presente
        self.assertIn("https://example.com/docs/integrations/intro", result["menu_links"])
        # O link de texto externo deve ser MANTIDO mesmo com o filtro de tema
        self.assertIn("https://camel.apache.org/manual/index.html", result["text_links"])
        # O link de texto interno de outro tema (wrong theme) deve ser REMOVIDO
        self.assertNotIn("https://example.com/docs/access-control/users", result["text_links"])

    @patch("requests.get")
    def test_fetch_html_soft_404_error(self, mock_get):
        # Configurar mock response com soft 404
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = """
        <html>
            <head><title>Page not found | Sensedia Docs</title></head>
            <body><h1>404</h1><p>Not found</p></body>
        </html>
        """
        mock_get.return_value = mock_resp
        
        extractor = DocLinkExtractor("https://example.com/docs/integrations")
        with self.assertRaises(FetchError):
            extractor.fetch_html()

    @patch("requests.Session")
    def test_soft_404_recursive_scan_discard(self, mock_session_class):
        mock_session = MagicMock()
        mock_session_class.return_value = mock_session
        
        main_html = """
        <html>
            <body>
                <nav>
                    <a href="/docs/integrations/soft-404-page">Soft 404 Page</a>
                    <a href="/docs/integrations/real-page">Real Page</a>
                </nav>
            </body>
        </html>
        """
        
        def mock_get(url, **kwargs):
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            if "soft-404-page" in url:
                mock_resp.text = "<html><head><title>Page Not Found</title></head><body><h1>404</h1></body></html>"
            else:
                mock_resp.text = "<html><head><title>Real Page Title</title></head><body><h1>Actual Content</h1></body></html>"
            return mock_resp
            
        mock_session.get.side_effect = mock_get
        
        extractor = DocLinkExtractor("https://example.com/docs/integrations", recursive=True)
        extractor.html_content = main_html
        result = extractor.extract()
        
        # A página de soft 404 deve ter sido descartada do menu_links
        self.assertNotIn("https://example.com/docs/integrations/soft-404-page", result["menu_links"])
        # A página real deve ser incluída
        self.assertIn("https://example.com/docs/integrations/real-page", result["menu_links"])

    @patch("requests.Session")
    def test_compiled_markdown_generation(self, mock_session_class):
        mock_session = MagicMock()
        mock_session_class.return_value = mock_session
        
        main_html = """
        <html>
            <body>
                <main>
                    <h1>Integrations Intro</h1>
                    <p>Welcome to our integrations docs.</p>
                </main>
                <nav>
                    <a href="/docs/integrations/page-one">Page One</a>
                </nav>
            </body>
        </html>
        """
        
        sub_html = """
        <html>
            <body>
                <main>
                    <h2>Page One Header</h2>
                    <p>Details about page one.</p>
                    <pre>code_block</pre>
                </main>
            </body>
        </html>
        """
        
        def mock_get(url, **kwargs):
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            if "page-one" in url:
                mock_resp.text = sub_html
            else:
                mock_resp.text = main_html
            return mock_resp
            
        mock_session.get.side_effect = mock_get
        
        extractor = DocLinkExtractor("https://example.com/docs/integrations", recursive=True)
        extractor.html_content = main_html
        result = extractor.extract()
        
        # O markdown compilado deve conter os títulos e textos das duas páginas
        compiled = result["compiled_markdown"]
        self.assertIn("# PÁGINA: https://example.com/docs/integrations", compiled)
        self.assertIn("# Integrations Intro", compiled)
        self.assertIn("Welcome to our integrations docs.", compiled)
        
        self.assertIn("# PÁGINA: https://example.com/docs/integrations/page-one", compiled)
        self.assertIn("## Page One Header", compiled)
        self.assertIn("Details about page one.", compiled)
        self.assertIn("```\ncode_block\n```", compiled)

if __name__ == "__main__":
    unittest.main()




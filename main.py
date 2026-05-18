import sys
import os
import json
import time
from urllib.parse import urlparse
from extractor import DocLinkExtractor, DocLinkExtractorError

# Cores ANSI para deixar o console premium no Windows
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
BLUE = "\033[94m"
RESET = "\033[0m"
BOLD = "\033[1m"

def enable_colors():
    """Habilita o suporte a cores ANSI no console do Windows se necessário."""
    if os.name == 'nt':
        try:
            import ctypes
            kernel32 = ctypes.windll.kernel32
            kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)
        except Exception:
            pass

def log_info(msg: str):
    print(f"{BLUE}[INFO]{RESET} {msg}")

def log_success(msg: str):
    print(f"{GREEN}{BOLD}[OK]{RESET} {msg}")

def log_warn(msg: str):
    print(f"{YELLOW}[AVISO]{RESET} {msg}")

def log_error(msg: str):
    print(f"{RED}{BOLD}[ERRO]{RESET} {msg}", file=sys.stderr)

def main():
    enable_colors()
    
    # Configuração de argumentos CLI premium com argparse
    import argparse
    parser = argparse.ArgumentParser(
        description="Mapeador e Extrator de Links de Documentação Premium (Estático & SPA)",
        formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument(
        "url",
        nargs="?",
        default=None,
        help="URL completa da página de documentação alvo."
    )
    parser.add_argument(
        "-f", "--filter",
        dest="filter_theme",
        default=None,
        help="Filtra a extração e o JSON final por um tema específico (ex: integrations)."
    )
    parser.add_argument(
        "-r", "--recursive",
        action="store_true",
        help="Realiza varredura profunda recursiva (Deep Scan) de todas as subpáginas de menu concorrentemente."
    )
    
    args = parser.parse_args()
    
    # 1. Obtenção da URL alvo caso não fornecida
    target_url = args.url
    if not target_url:
        try:
            target_url = input(f"{BOLD}Digite a URL da documentação alvo:{RESET} ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nExecução cancelada pelo usuário.")
            sys.exit(1)
            
    if not target_url:
        log_error("Nenhuma URL foi fornecida.")
        sys.exit(1)
        
    log_info(f"Iniciando mapeamento para: {BOLD}{target_url}{RESET}")
    if args.filter_theme:
        log_info(f"Filtro de tema ativo: {BOLD}'{args.filter_theme}'{RESET}")
    if args.recursive:
        log_info(f"Modo recursivo (Deep Scan) ativado!")
        
    start_time = time.time()
    
    try:
        # 2. Inicialização do Extrator
        extractor = DocLinkExtractor(
            target_url=target_url,
            filter_theme=args.filter_theme,
            recursive=args.recursive
        )
        
        # 3. Busca do Conteúdo HTML
        log_info("Buscando conteúdo HTML da página...")
        extractor.fetch_html()
        
        # 4. Extração e Categorização dos Links
        log_info("Analisando e categorizando links...")
        result = extractor.extract()
        
        # 5. Escrita do Arquivo de Saída
        output_filename = "links_extraidos.json"
        compiled_markdown = result.pop("compiled_markdown", "")
        
        log_info(f"Salvando resultados em '{output_filename}'...")
        with open(output_filename, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
            
        md_filename = "conteudo_compilado.md"
        if compiled_markdown:
            log_info(f"Salvando conteúdo Markdown consolidado para NotebookLM em '{md_filename}'...")
            with open(md_filename, "w", encoding="utf-8") as f:
                f.write(compiled_markdown)
            
        duration = time.time() - start_time
        log_success(f"Varredura concluída com sucesso em {duration:.2f} segundos!")
        print(f"  - Links de Menu: {len(result['menu_links'])}")
        print(f"  - Links de Texto: {len(result['text_links'])}")
        print(f"  - Links de Vídeo: {len(result['video_links'])}")
        
        # Mostrar contagem de temas se disponível
        themes = result.get("grouped_by_theme", {})
        if themes:
            print(f"  - Temas Identificados: {len(themes)} ({', '.join(themes.keys())})")
            
        print(f"  - Resultados salvos em: '{output_filename}'")
        if compiled_markdown:
            print(f"  - Arquivo consolidado NotebookLM salvo em: '{md_filename}'")
        
    except DocLinkExtractorError as e:
        log_error(str(e))
        sys.exit(2)
    except Exception as e:
        log_error(f"Ocorreu um erro inesperado: {str(e)}")
        sys.exit(3)

if __name__ == "__main__":
    main()

"""Syntax highlight para respostas com código."""
import re

try:
    from pygments import highlight
    from pygments.lexers import get_lexer_by_name, guess_lexer
    from pygments.formatters import TerminalTrueColorFormatter
    HAS_PYGMENTS = True
except ImportError:
    HAS_PYGMENTS = False


def highlight_response(text: str) -> str:
    """Aplica syntax highlight em blocos de código na resposta."""
    if not HAS_PYGMENTS:
        return text

    def replace_code_block(match):
        lang = match.group(1) or ""
        code = match.group(2)
        try:
            if lang:
                lexer = get_lexer_by_name(lang, stripall=True)
            else:
                lexer = guess_lexer(code)
            return highlight(code, lexer, TerminalTrueColorFormatter(style="monokai"))
        except Exception:
            return match.group(0)

    # Procura blocos ```lang\ncode\n```
    pattern = r'```(\w*)\n(.*?)```'
    return re.sub(pattern, replace_code_block, text, flags=re.DOTALL)

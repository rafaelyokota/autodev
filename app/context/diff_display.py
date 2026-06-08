"""Mostra diff colorido antes de aplicar edições."""
import difflib


def show_diff(old_content: str, new_content: str, filepath: str = "") -> str:
    """Gera diff colorido (ANSI) entre conteúdo antigo e novo."""
    old_lines = old_content.splitlines(keepends=True)
    new_lines = new_content.splitlines(keepends=True)

    diff = difflib.unified_diff(old_lines, new_lines, fromfile=f"a/{filepath}", tofile=f"b/{filepath}", lineterm="")

    colored = []
    for line in diff:
        if line.startswith("+++") or line.startswith("---"):
            colored.append(f"\033[1m{line}\033[0m")
        elif line.startswith("+"):
            colored.append(f"\033[32m{line}\033[0m")  # Verde
        elif line.startswith("-"):
            colored.append(f"\033[31m{line}\033[0m")  # Vermelho
        elif line.startswith("@@"):
            colored.append(f"\033[36m{line}\033[0m")  # Cyan
        else:
            colored.append(line)

    return "\n".join(colored) if colored else "(sem diferenças)"


def show_str_replace_diff(filepath: str, old_str: str, new_str: str) -> str:
    """Gera diff para uma operação str_replace."""
    return show_diff(old_str, new_str, filepath)

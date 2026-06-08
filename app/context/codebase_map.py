"""Gera mapa de símbolos do projeto via AST (funções, classes, métodos)."""
import ast
import os

IGNORE_DIRS = {".git", "__pycache__", "node_modules", ".venv", ".autodev_backups", "dist", "build"}


def generate_codebase_map(project_path: str, max_files: int = 100) -> str:
    """Retorna mapa de símbolos do projeto para incluir no prompt."""
    symbols = []
    count = 0

    for root, dirs, files in os.walk(project_path):
        dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
        for fname in sorted(files):
            if not fname.endswith(".py") or count >= max_files:
                continue
            filepath = os.path.join(root, fname)
            rel_path = os.path.relpath(filepath, project_path)
            try:
                with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                    tree = ast.parse(f.read())
                file_symbols = _extract_symbols(tree, rel_path)
                if file_symbols:
                    symbols.append(file_symbols)
                count += 1
            except (SyntaxError, Exception):
                continue

    if not symbols:
        return ""
    return "MAPA DE SÍMBOLOS DO PROJETO:\n" + "\n".join(symbols)


def _extract_symbols(tree: ast.AST, filepath: str) -> str:
    """Extrai funções e classes de um AST."""
    items = []
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, ast.ClassDef):
            methods = [n.name for n in ast.iter_child_nodes(node) if isinstance(n, ast.FunctionDef)]
            methods_str = f" [{', '.join(methods[:8])}]" if methods else ""
            items.append(f"  class {node.name}{methods_str}")
        elif isinstance(node, ast.FunctionDef):
            args = [a.arg for a in node.args.args if a.arg != "self"][:5]
            items.append(f"  def {node.name}({', '.join(args)})")

    if not items:
        return ""
    return f"📄 {filepath}:\n" + "\n".join(items)

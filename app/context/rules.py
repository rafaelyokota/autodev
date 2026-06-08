"""Carrega regras do projeto (.autodev/rules.md e context files)."""
import os

CONTEXT_FILES = [".autodev/rules.md", ".autodev/context.md", ".autodev_context", "AGENTS.md"]


def load_project_rules(project_path: str) -> str:
    """Carrega e concatena todos os context files encontrados."""
    rules = []
    for filename in CONTEXT_FILES:
        filepath = os.path.join(project_path, filename)
        if os.path.isfile(filepath):
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    content = f.read().strip()
                if content:
                    rules.append(f"[{filename}]:\n{content}")
            except Exception:
                continue
    if not rules:
        return ""
    return "REGRAS DO PROJETO:\n" + "\n---\n".join(rules)

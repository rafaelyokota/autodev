"""Auto-compaction: resume conversa quando excede limite."""


MAX_CONTEXT_CHARS = 6000


def compact_context(messages: list[dict], max_chars: int = MAX_CONTEXT_CHARS) -> str:
    """Compacta histórico mantendo as mensagens mais recentes + resumo das antigas."""
    if not messages:
        return ""

    # Calcula total
    total = sum(len(m.get("content", "")) for m in messages)
    if total <= max_chars:
        # Cabe tudo — retorna sem compactar
        return "\n".join(f"[{m['role']}]: {m['content']}" for m in messages)

    # Separa: mensagens recentes (cabem no limite) + antigas (resumir)
    recent = []
    recent_chars = 0
    cutoff = max_chars * 0.7  # 70% para recentes

    for msg in reversed(messages):
        entry = f"[{msg['role']}]: {msg['content']}"
        if recent_chars + len(entry) > cutoff:
            break
        recent.insert(0, entry)
        recent_chars += len(entry)

    # Resumo das mensagens antigas
    old_count = len(messages) - len(recent)
    if old_count > 0:
        old_msgs = messages[:old_count]
        # Pega só os tópicos (primeiras 50 chars de cada)
        topics = [m["content"][:50] for m in old_msgs if m["role"] == "user"]
        summary = f"[RESUMO: {old_count} mensagens anteriores sobre: {'; '.join(topics[:5])}]"
        return summary + "\n" + "\n".join(recent)

    return "\n".join(recent)

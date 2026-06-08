"""Sistema de logging do AutoDev-CLI com rotação de arquivos."""
import os
import logging
from logging.handlers import RotatingFileHandler

LOG_DIR = os.environ.get("AUTODEV_LOG_DIR", "/chrome-profile/.autodev_logs")
LOG_FILE = os.path.join(LOG_DIR, "autodev.log")
ERROR_LOG_FILE = os.path.join(LOG_DIR, "errors.log")
INTERACTION_LOG_FILE = os.path.join(LOG_DIR, "interactions.log")

# Configuração padrão (pode ser overridden via logging.conf)
MAX_BYTES = 5 * 1024 * 1024  # 5MB por arquivo
BACKUP_COUNT = 5              # Mantém 5 arquivos rotacionados

os.makedirs(LOG_DIR, exist_ok=True)


def setup_logging():
    """Configura o sistema de logging com 3 loggers separados."""

    # ═══ Logger principal (tudo) ═══
    main_logger = logging.getLogger("autodev")
    main_logger.setLevel(logging.DEBUG)
    main_handler = RotatingFileHandler(LOG_FILE, maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT, encoding="utf-8")
    main_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
    main_logger.addHandler(main_handler)

    # ═══ Logger de erros (só erros) ═══
    error_logger = logging.getLogger("autodev.errors")
    error_logger.setLevel(logging.ERROR)
    error_handler = RotatingFileHandler(ERROR_LOG_FILE, maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT, encoding="utf-8")
    error_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s\n%(exc_info)s"))
    error_logger.addHandler(error_handler)

    # ═══ Logger de interações (input/output da IA) ═══
    interaction_logger = logging.getLogger("autodev.interactions")
    interaction_logger.setLevel(logging.INFO)
    interaction_handler = RotatingFileHandler(INTERACTION_LOG_FILE, maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT, encoding="utf-8")
    interaction_handler.setFormatter(logging.Formatter("%(asctime)s | %(message)s"))
    interaction_logger.addHandler(interaction_handler)

    return main_logger


def log_user_input(task: str, model: str = ""):
    logger = logging.getLogger("autodev.interactions")
    logger.info(f"[USER → {model}] {task}")


def log_ai_response(response: str, model: str = "", elapsed: float = 0):
    logger = logging.getLogger("autodev.interactions")
    preview = response[:500].replace("\n", "\\n")
    logger.info(f"[AI ← {model}] ({elapsed:.1f}s) {preview}")


def log_tool_execution(tool_name: str, params: dict, result: str):
    logger = logging.getLogger("autodev.interactions")
    params_str = str(params)[:200]
    result_str = result[:300].replace("\n", "\\n")
    logger.info(f"[TOOL] {tool_name}({params_str}) → {result_str}")


def log_error(msg: str, exc=None):
    logger = logging.getLogger("autodev.errors")
    if exc:
        logger.error(msg, exc_info=exc)
    else:
        logger.error(msg)
    # Também no log principal
    logging.getLogger("autodev").error(msg)


def log_event(msg: str):
    logging.getLogger("autodev").info(msg)

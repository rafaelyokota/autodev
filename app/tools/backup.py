import os
import shutil
import time

BACKUP_DIR = ".autodev_backups"
IGNORE_DIRS = {".git", "__pycache__", "node_modules", ".venv", BACKUP_DIR}


class BackupManager:
    """Sistema de backup interno por snapshots (cópia de arquivos, sem git)."""

    def __init__(self, project_path: str):
        self.project_path = project_path
        self.backup_root = os.path.join(project_path, BACKUP_DIR)
        os.makedirs(self.backup_root, exist_ok=True)

    def snapshot(self, label: str = "") -> str:
        """Cria snapshot do estado atual. Retorna o ID do snapshot."""
        snap_id = f"{int(time.time())}_{label.replace(' ', '_')[:30]}"
        snap_dir = os.path.join(self.backup_root, snap_id)
        os.makedirs(snap_dir)

        for root, dirs, files in os.walk(self.project_path):
            dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
            for f in files:
                src = os.path.join(root, f)
                rel = os.path.relpath(src, self.project_path)
                dst = os.path.join(snap_dir, rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)

        return snap_id

    def restore(self, snap_id: str = "") -> bool:
        """Restaura o snapshot mais recente (ou um específico). Retorna True se sucesso."""
        if not snap_id:
            snap_id = self._latest_id()
        if not snap_id:
            return False

        snap_dir = os.path.join(self.backup_root, snap_id)
        if not os.path.isdir(snap_dir):
            return False

        # Remove arquivos atuais do projeto (exceto IGNORE_DIRS)
        for root, dirs, files in os.walk(self.project_path):
            dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
            for f in files:
                os.remove(os.path.join(root, f))

        # Copia snapshot de volta
        for root, dirs, files in os.walk(snap_dir):
            for f in files:
                src = os.path.join(root, f)
                rel = os.path.relpath(src, snap_dir)
                dst = os.path.join(self.project_path, rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)

        return True

    def list_snapshots(self) -> list[str]:
        """Lista IDs de snapshots (mais recente primeiro)."""
        if not os.path.isdir(self.backup_root):
            return []
        snaps = sorted(os.listdir(self.backup_root), reverse=True)
        return [s for s in snaps if os.path.isdir(os.path.join(self.backup_root, s))]

    def cleanup(self, keep: int = 10):
        """Mantém apenas os N snapshots mais recentes."""
        snaps = self.list_snapshots()
        for old in snaps[keep:]:
            shutil.rmtree(os.path.join(self.backup_root, old), ignore_errors=True)

    def _latest_id(self) -> str:
        snaps = self.list_snapshots()
        return snaps[0] if snaps else ""

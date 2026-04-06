import logging
import subprocess
from pathlib import Path

from agentforge.config import settings

logger = logging.getLogger(__name__)


class GitOperations:
    """Operaciones locales de git: clone, branch, commit, push."""

    def __init__(self, workspace_dir: str | None = None):
        self.workspace = Path(workspace_dir or settings.workspace_dir)
        self.workspace.mkdir(parents=True, exist_ok=True)

    def clone(self, repo_url: str, branch: str, token: str = "", ssh_key_path: str | None = None) -> Path:
        """Clona un repo con HTTPS (token) o SSH (key). Si ya existe, hace pull."""
        repo_name = repo_url.rstrip("/").split("/")[-1].replace(".git", "")
        target = self.workspace / repo_name

        env_extra = self._ssh_env(ssh_key_path) if ssh_key_path else None

        if target.exists():
            logger.info("Repo already cloned at %s, pulling latest", target)
            self._run(["git", "fetch", "origin"], cwd=target, env_extra=env_extra)
            self._run(["git", "checkout", branch], cwd=target, env_extra=env_extra)
            self._run(["git", "pull", "origin", branch], cwd=target, env_extra=env_extra)
            return target

        if ssh_key_path:
            # SSH clone: git clone git@github.com:owner/repo.git
            self._run(["git", "clone", "--branch", branch, repo_url, str(target)], env_extra=env_extra)
        else:
            # HTTPS clone con token
            authed_url = self._inject_token(repo_url, token)
            self._run(["git", "clone", "--branch", branch, authed_url, str(target)])

        logger.info("Cloned %s to %s", repo_url, target)
        return target

    def attach_local(self, local_path: str) -> Path:
        """Registra un repo local existente sin clonar."""
        path = Path(local_path)
        if not path.exists():
            raise FileNotFoundError(f"Local path not found: {local_path}")
        if not (path / ".git").exists():
            raise ValueError(f"Not a git repository: {local_path}")
        logger.info("Attached local repo at %s", path)
        return path

    def checkout_new_branch(self, repo_path: Path, branch: str) -> None:
        self._run(["git", "checkout", "-b", branch], cwd=repo_path)
        logger.info("Created and checked out branch %s", branch)

    def commit_and_push(
        self, repo_path: Path, message: str, branch: str,
        token: str = "", repo_url: str = "", ssh_key_path: str | None = None,
    ) -> None:
        self._run(["git", "add", "-A"], cwd=repo_path)

        # Verificar si hay cambios staged
        result = subprocess.run(
            ["git", "diff", "--cached", "--quiet"],
            cwd=repo_path,
            capture_output=True,
        )
        if result.returncode == 0:
            logger.warning("No changes to commit")
            return

        self._run(
            ["git", "commit", "-m", message],
            cwd=repo_path,
            env_extra={
                "GIT_AUTHOR_NAME": "AgentForge",
                "GIT_AUTHOR_EMAIL": "agentforge@bot.local",
                "GIT_COMMITTER_NAME": "AgentForge",
                "GIT_COMMITTER_EMAIL": "agentforge@bot.local",
            },
        )

        ssh_env = self._ssh_env(ssh_key_path) if ssh_key_path else None

        if ssh_key_path:
            self._run(["git", "push", "-u", "origin", branch], cwd=repo_path, env_extra=ssh_env)
        elif token and repo_url:
            authed_url = self._inject_token(repo_url, token)
            self._run(["git", "remote", "set-url", "origin", authed_url], cwd=repo_path)
            self._run(["git", "push", "-u", "origin", branch], cwd=repo_path)
        else:
            # Push sin auth (local o ya configurado)
            self._run(["git", "push", "-u", "origin", branch], cwd=repo_path)

        logger.info("Committed and pushed to %s", branch)

    def _ssh_env(self, key_path: str) -> dict[str, str]:
        """Genera env vars para usar una SSH key específica."""
        return {"GIT_SSH_COMMAND": f"ssh -i {key_path} -o StrictHostKeyChecking=no"}

    def _inject_token(self, repo_url: str, token: str) -> str:
        if repo_url.startswith("https://"):
            return repo_url.replace("https://", f"https://x-access-token:{token}@")
        return repo_url

    def _run(
        self,
        cmd: list[str],
        cwd: Path | None = None,
        env_extra: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess:
        import os

        env = os.environ.copy()
        if env_extra:
            env.update(env_extra)

        result = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env=env)
        if result.returncode != 0:
            logger.error("Git command failed: %s\nstderr: %s", " ".join(cmd), result.stderr)
            raise RuntimeError(f"Git command failed: {result.stderr}")
        return result

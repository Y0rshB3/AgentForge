from agentforge.git.base import GitPlatformAdapter
from agentforge.git.bitbucket import BitbucketAdapter
from agentforge.git.github import GitHubAdapter
from agentforge.git.gitlab import GitLabAdapter


def get_git_adapter(platform: str, token: str, base_url: str | None = None) -> GitPlatformAdapter:
    """Factory para obtener el adapter correcto según la plataforma Git del proyecto."""
    if platform == "github":
        return GitHubAdapter(token)
    elif platform == "gitlab":
        return GitLabAdapter(token, base_url or "https://gitlab.com")
    elif platform == "bitbucket":
        return BitbucketAdapter(token)
    else:
        raise ValueError(f"Unsupported git platform: {platform}. Use: github, gitlab, bitbucket")

import logging

from github import Auth, Github

from agentforge.git.base import GitPlatformAdapter, PRResult

logger = logging.getLogger(__name__)


class GitHubAdapter(GitPlatformAdapter):
    """Implementación de GitPlatform para GitHub usando PyGithub."""

    def __init__(self, token: str):
        auth = Auth.Token(token)
        self._gh = Github(auth=auth)

    async def create_branch(self, repo: str, branch: str, from_branch: str = "main") -> None:
        gh_repo = self._gh.get_repo(repo)
        source = gh_repo.get_branch(from_branch)
        gh_repo.create_git_ref(
            ref=f"refs/heads/{branch}",
            sha=source.commit.sha,
        )
        logger.info("Created branch %s on %s from %s", branch, repo, from_branch)

    async def create_pull_request(
        self, repo: str, title: str, body: str, head: str, base: str = "main"
    ) -> PRResult:
        gh_repo = self._gh.get_repo(repo)
        pr = gh_repo.create_pull(
            title=title,
            body=body,
            head=head,
            base=base,
        )
        logger.info("Created PR #%d on %s: %s", pr.number, repo, pr.html_url)
        return PRResult(number=pr.number, url=pr.html_url, title=pr.title)

    async def add_comment(self, repo: str, pr_number: int, body: str) -> None:
        gh_repo = self._gh.get_repo(repo)
        pr = gh_repo.get_pull(pr_number)
        pr.create_issue_comment(body)
        logger.info("Added comment to PR #%d on %s", pr_number, repo)

    def close(self):
        self._gh.close()

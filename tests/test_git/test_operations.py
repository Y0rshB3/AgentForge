
from agentforge.git.base import PRResult
from agentforge.git.operations import GitOperations


def test_inject_token():
    ops = GitOperations("/tmp/test")
    result = ops._inject_token("https://github.com/owner/repo.git", "my-token")
    assert result == "https://x-access-token:my-token@github.com/owner/repo.git"


def test_inject_token_no_https():
    ops = GitOperations("/tmp/test")
    result = ops._inject_token("git@github.com:owner/repo.git", "my-token")
    assert result == "git@github.com:owner/repo.git"  # No modifica SSH URLs


def test_pr_result():
    pr = PRResult(number=42, url="https://github.com/owner/repo/pull/42", title="feat: test")
    assert pr.number == 42
    assert "pull/42" in pr.url
    assert pr.title == "feat: test"

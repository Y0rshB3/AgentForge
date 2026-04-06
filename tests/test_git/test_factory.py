import pytest

from agentforge.git.bitbucket import BitbucketAdapter
from agentforge.git.factory import get_git_adapter
from agentforge.git.github import GitHubAdapter
from agentforge.git.gitlab import GitLabAdapter


def test_factory_github():
    adapter = get_git_adapter("github", "fake-token")
    assert isinstance(adapter, GitHubAdapter)


def test_factory_gitlab():
    adapter = get_git_adapter("gitlab", "fake-token")
    assert isinstance(adapter, GitLabAdapter)


def test_factory_bitbucket():
    adapter = get_git_adapter("bitbucket", "fake-token")
    assert isinstance(adapter, BitbucketAdapter)


def test_factory_gitlab_custom_url():
    adapter = get_git_adapter("gitlab", "fake-token", base_url="https://gitlab.mycompany.com")
    assert isinstance(adapter, GitLabAdapter)


def test_factory_unsupported():
    with pytest.raises(ValueError, match="Unsupported git platform"):
        get_git_adapter("svn", "fake-token")

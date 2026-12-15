# SPDX-FileCopyrightText: 2023-present Datadog, Inc. <dev@datadoghq.com>
#
# SPDX-License-Identifier: MIT
import json
import time
from unittest import mock

import pytest
from httpx import Request, Response
from textual.widgets import Static

from ddqa.models.config.team import TeamConfig
from ddqa.models.github import PullRequestLabel
from ddqa.models.github import TestCandidate as Candidate
from ddqa.utils.git import GitCommit
from ddqa.utils.network import ResponsiveNetworkClient


@pytest.fixture(scope='module', autouse=True)
def mock_remote_url():
    with mock.patch('ddqa.utils.git.GitRepository.get_remote_url', return_value='https://github.com/org/repo.git'):
        yield


@pytest.mark.parametrize(
    'url, repo_id', [('https://github.com/foo/bar.git', 'foo/bar'), ('username@github.com:foo/bar.git', 'foo/bar')]
)
def test_repo_id(app, git_repository, url, repo_id):
    app.configure(
        git_repository,
        caching=True,
        data={
            'github': {'user': 'foo', 'token': 'bar'},
            'jira': {'email': 'foo@bar.baz', 'token': 'bar'},
            'datadog': {'api_key': 'baz', 'app_key': 'baz'},
        },
    )

    with mock.patch('ddqa.utils.git.GitRepository.get_remote_url', return_value=url):
        assert app.github.repo_id == repo_id


def test_load_global_config(app, git_repository):
    app.configure(
        git_repository,
        caching=True,
        data={
            'github': {'user': 'foo', 'token': 'bar'},
            'jira': {'email': 'foo@bar.baz', 'token': 'bar'},
            'datadog': {'api_key': 'baz', 'app_key': 'baz'},
        },
    )

    source = 'https://example.com/config.toml'
    assert app.github.load_global_config(source) == {}

    app.github.cache.save_global_config(source, {'members': {'g1': 'j1'}})
    assert app.github.load_global_config(source) == {'members': {'g1': 'j1'}}


class TestCandidates:
    async def test_pr(self, app, git_repository, mocker):
        app.configure(
            git_repository,
            caching=True,
            data={
                'github': {'user': 'foo', 'token': 'bar'},
                'jira': {'email': 'foo@bar.baz', 'token': 'bar'},
                'datadog': {'api_key': 'baz', 'app_key': 'baz'},
            },
        )

        response_mock = mocker.patch(
            'httpx.AsyncClient.get',
            side_effect=[
                Response(
                    200,
                    request=Request('GET', ''),
                    content=json.dumps(
                        {
                            'items': [
                                {
                                    'number': '123',
                                    'title': 'title123',
                                    'user': {'login': 'username123', 'html_url': 'https://github.com/username123'},
                                    'labels': [
                                        {'name': 'label1', 'color': '632ca6'},
                                        {'name': 'label2', 'color': '632ca6'},
                                    ],
                                    'body': 'foo\r\nbar',
                                },
                            ],
                        },
                    ),
                ),
                Response(
                    200,
                    request=Request('GET', ''),
                    content=json.dumps(
                        [
                            {
                                'user': {'login': 'username1', 'html_url': 'https://github.com/username1'},
                                'author_association': 'MEMBER',
                            },
                            {
                                'user': {'login': 'username2', 'html_url': 'https://github.com/username2'},
                                'author_association': 'COLLABORATOR',
                            },
                            {
                                'user': {'login': 'username1', 'html_url': 'https://github.com/username1'},
                                'author_association': 'MEMBER',
                            },
                        ],
                    ),
                ),
            ],
        )

        candidate = await app.github.get_candidate(
            ResponsiveNetworkClient(Static()), GitCommit(hash='hash9000', subject='subject9000')
        )
        assert response_mock.call_args_list == [
            mocker.call(
                'https://api.github.com/search/issues',
                auth=('foo', 'bar'),
                params={
                    'q': 'hash9000 AND repo:org/repo AND is:merged AND is:pull-request',
                    'advanced_search': True,
                },
            ),
            mocker.call('https://api.github.com/repos/org/repo/pulls/123/reviews', auth=('foo', 'bar')),
        ]

        assert candidate.model_dump() == {
            'id': '123',
            'title': 'title123',
            'url': 'https://github.com/org/repo/pull/123',
            'user': 'username123',
            'user_url': 'https://github.com/username123',
            'labels': [{'name': 'label1', 'color': '632ca6'}, {'name': 'label2', 'color': '632ca6'}],
            'body': 'foo\nbar',
            'reviewers': [
                {'name': 'username1', 'association': 'member'},
                {'name': 'username2', 'association': 'collaborator'},
            ],
            'assigned_teams': set(),
        }

    async def test_get_candidates(self, app, git_repository, mocker):
        app.configure(
            git_repository,
            caching=True,
            data={
                'github': {'user': 'foo', 'token': 'bar'},
                'jira': {'email': 'foo@bar.baz', 'token': 'bar'},
                'datadog': {'api_key': 'baz', 'app_key': 'baz'},
            },
        )

        response_mock = mocker.patch(
            'httpx.AsyncClient.get',
            side_effect=[
                Response(
                    200,
                    request=Request('GET', ''),
                    content=json.dumps(
                        {
                            'items': [
                                {
                                    'number': '123',
                                    'title': 'title123',
                                    'user': {'login': 'username123', 'html_url': 'https://github.com/username123'},
                                    'labels': [
                                        {'name': 'label1', 'color': '632ca6'},
                                        {'name': 'label2', 'color': '632ca6'},
                                    ],
                                    'body': 'foo\r\nbar',
                                },
                            ],
                        },
                    ),
                ),
                Response(
                    200,
                    request=Request('GET', ''),
                    content=json.dumps(
                        [
                            {
                                'user': {'login': 'username1', 'html_url': 'https://github.com/username1'},
                                'author_association': 'MEMBER',
                            },
                            {
                                'user': {'login': 'username2', 'html_url': 'https://github.com/username2'},
                                'author_association': 'COLLABORATOR',
                            },
                            {
                                'user': {'login': 'username1', 'html_url': 'https://github.com/username1'},
                                'author_association': 'MEMBER',
                            },
                        ],
                    ),
                ),
            ],
        )

        candidates = []

        async for model, index, ignore in app.github.get_candidates(
            ResponsiveNetworkClient(Static()), [GitCommit(hash='hash9000', subject='subject9000')]
        ):
            candidates.append((model, index, ignore))

        assert response_mock.call_args_list == [
            mocker.call(
                'https://api.github.com/search/issues',
                auth=('foo', 'bar'),
                params={
                    'q': 'hash9000 AND repo:org/repo AND is:merged AND is:pull-request',
                    'advanced_search': True,
                },
            ),
            mocker.call('https://api.github.com/repos/org/repo/pulls/123/reviews', auth=('foo', 'bar')),
        ]

        assert len(candidates) == 1
        assert candidates == [
            (
                Candidate(
                    **{
                        'id': '123',
                        'title': 'title123',
                        'url': 'https://github.com/org/repo/pull/123',
                        'user': 'username123',
                        'user_url': 'https://github.com/username123',
                        'labels': [{'name': 'label1', 'color': '632ca6'}, {'name': 'label2', 'color': '632ca6'}],
                        'body': 'foo\nbar',
                        'reviewers': [
                            {'name': 'username1', 'association': 'member'},
                            {'name': 'username2', 'association': 'collaborator'},
                        ],
                    }
                ),
                0,
                0,
            )
        ]

    async def test_get_candidates_pr_ignored(self, app, git_repository, mocker):
        app.configure(
            git_repository,
            caching=True,
            data={
                'github': {'user': 'foo', 'token': 'bar'},
                'jira': {'email': 'foo@bar.baz', 'token': 'bar'},
                'datadog': {'api_key': 'baz', 'app_key': 'baz'},
            },
        )

        response_mock = mocker.patch(
            'httpx.AsyncClient.get',
            side_effect=[
                Response(
                    200,
                    request=Request('GET', ''),
                    content=json.dumps(
                        {
                            'items': [
                                {
                                    'number': '123',
                                    'title': 'title123',
                                    'user': {'login': 'username123', 'html_url': 'https://github.com/username123'},
                                    'labels': [
                                        {'name': 'label1', 'color': '632ca6'},
                                        {'name': 'label2', 'color': '632ca6'},
                                    ],
                                    'body': 'foo\r\nbar',
                                },
                            ],
                        },
                    ),
                ),
                Response(
                    200,
                    request=Request('GET', ''),
                    content=json.dumps(
                        [
                            {
                                'user': {'login': 'username1', 'html_url': 'https://github.com/username1'},
                                'author_association': 'MEMBER',
                            },
                            {
                                'user': {'login': 'username2', 'html_url': 'https://github.com/username2'},
                                'author_association': 'COLLABORATOR',
                            },
                            {
                                'user': {'login': 'username1', 'html_url': 'https://github.com/username1'},
                                'author_association': 'MEMBER',
                            },
                        ],
                    ),
                ),
            ],
        )

        candidates = []

        async for model, index, ignore in app.github.get_candidates(
            ResponsiveNetworkClient(Static()),
            [GitCommit(hash='hash9000', subject='subject9000')],
            ['label1'],
        ):
            candidates.append((model, index, ignore))

        assert response_mock.call_args_list == [
            mocker.call(
                'https://api.github.com/search/issues',
                auth=('foo', 'bar'),
                params={
                    'q': 'hash9000 AND repo:org/repo AND is:merged AND is:pull-request',
                    'advanced_search': True,
                },
            ),
            mocker.call('https://api.github.com/repos/org/repo/pulls/123/reviews', auth=('foo', 'bar')),
        ]

        assert candidates == [(None, 0, 1)]

    async def test_get_candidates_pr_qa_done_label(self, app, git_repository, mocker):
        app.configure(
            git_repository,
            caching=True,
            data={
                'github': {'user': 'foo', 'token': 'bar'},
                'jira': {'email': 'foo@bar.baz', 'token': 'bar'},
                'datadog': {'api_key': 'baz', 'app_key': 'baz'},
            },
        )

        response_mock = mocker.patch(
            'httpx.AsyncClient.get',
            side_effect=[
                Response(
                    200,
                    request=Request('GET', ''),
                    content=json.dumps(
                        {
                            'items': [
                                {
                                    'number': '123',
                                    'title': 'title123',
                                    'user': {'login': 'username123', 'html_url': 'https://github.com/username123'},
                                    'labels': [
                                        {'name': 'qa/done', 'color': '632ca6'},
                                    ],
                                    'body': 'foo\r\nbar',
                                },
                            ],
                        },
                    ),
                ),
                Response(
                    200,
                    request=Request('GET', ''),
                    content=json.dumps(
                        [
                            {
                                'user': {'login': 'username1', 'html_url': 'https://github.com/username1'},
                                'author_association': 'MEMBER',
                            },
                        ],
                    ),
                ),
            ],
        )

        candidates = []

        async for model, index, ignore in app.github.get_candidates(
            ResponsiveNetworkClient(Static()),
            [GitCommit(hash='hash9000', subject='subject9000')],
        ):
            candidates.append((model, index, ignore))

        assert response_mock.call_args_list == [
            mocker.call(
                'https://api.github.com/search/issues',
                auth=('foo', 'bar'),
                params={
                    'q': 'hash9000 AND repo:org/repo AND is:merged AND is:pull-request',
                    'advanced_search': True,
                },
            ),
            mocker.call('https://api.github.com/repos/org/repo/pulls/123/reviews', auth=('foo', 'bar')),
        ]

        # PR should be ignored automatically due to qa/done label
        assert candidates == [(None, 0, 1)]

    async def test_get_candidates_pr_qa_no_code_change_label(self, app, git_repository, mocker):
        app.configure(
            git_repository,
            caching=True,
            data={
                'github': {'user': 'foo', 'token': 'bar'},
                'jira': {'email': 'foo@bar.baz', 'token': 'bar'},
                'datadog': {'api_key': 'baz', 'app_key': 'baz'},
            },
        )

        response_mock = mocker.patch(
            'httpx.AsyncClient.get',
            side_effect=[
                Response(
                    200,
                    request=Request('GET', ''),
                    content=json.dumps(
                        {
                            'items': [
                                {
                                    'number': '456',
                                    'title': 'title456',
                                    'user': {'login': 'username456', 'html_url': 'https://github.com/username456'},
                                    'labels': [
                                        {'name': 'qa/no-code-change', 'color': '632ca6'},
                                    ],
                                    'body': 'documentation update',
                                },
                            ],
                        },
                    ),
                ),
                Response(
                    200,
                    request=Request('GET', ''),
                    content=json.dumps(
                        [
                            {
                                'user': {'login': 'username1', 'html_url': 'https://github.com/username1'},
                                'author_association': 'MEMBER',
                            },
                        ],
                    ),
                ),
            ],
        )

        candidates = []

        async for model, index, ignore in app.github.get_candidates(
            ResponsiveNetworkClient(Static()),
            [GitCommit(hash='hash9001', subject='subject9001')],
        ):
            candidates.append((model, index, ignore))

        assert response_mock.call_args_list == [
            mocker.call(
                'https://api.github.com/search/issues',
                auth=('foo', 'bar'),
                params={
                    'q': 'hash9001 AND repo:org/repo AND is:merged AND is:pull-request',
                    'advanced_search': True,
                },
            ),
            mocker.call('https://api.github.com/repos/org/repo/pulls/456/reviews', auth=('foo', 'bar')),
        ]

        # PR should be ignored automatically due to qa/no-code-change label
        assert candidates == [(None, 0, 1)]

    async def test_get_candidates_pr_labels(self, app, git_repository, mocker):
        app.configure(
            git_repository,
            caching=True,
            data={
                'github': {'user': 'foo', 'token': 'bar'},
                'jira': {'email': 'foo@bar.baz', 'token': 'bar'},
                'datadog': {'api_key': 'baz', 'app_key': 'baz'},
            },
        )

        mocker.patch(
            'ddqa.utils.github.GitHubRepository.get_candidate',
            side_effect=(
                Candidate.model_construct(
                    id='1',
                    labels=[
                        PullRequestLabel.model_construct(name='label1'),
                        PullRequestLabel.model_construct(name='label2'),
                    ],
                ),
                Candidate.model_construct(
                    id='2',
                    labels=[
                        PullRequestLabel.model_construct(name='label2'),
                        PullRequestLabel.model_construct(name='label3'),
                    ],
                ),
            ),
        )

        candidates = []

        async for model, index, ignore in app.github.get_candidates(
            ResponsiveNetworkClient(Static()),
            [GitCommit(hash='hash9000', subject='subject9000'), GitCommit(hash='hash9001', subject='subject9001')],
            [],
            ['label1'],
        ):
            candidates.append((model, index, ignore))

        assert len(candidates) == 2
        assert candidates[0][0].id == '1'
        assert candidates[0][1] == 0
        assert candidates[0][2] == 0

        assert candidates[1][0] is None
        assert candidates[1][1] == 1
        assert candidates[1][2] == 1

    async def test_no_pr(self, app, git_repository, mocker):
        app.configure(
            git_repository,
            caching=True,
            data={
                'github': {'user': 'foo', 'token': 'bar'},
                'jira': {'email': 'foo@bar.baz', 'token': 'bar'},
                'datadog': {'api_key': 'baz', 'app_key': 'baz'},
            },
        )

        response_mock = mocker.patch(
            'httpx.AsyncClient.get',
            return_value=Response(
                200,
                request=Request('GET', ''),
                content=json.dumps({'items': []}),
            ),
        )

        candidate = await app.github.get_candidate(
            ResponsiveNetworkClient(Static()), GitCommit(hash='hash9000', subject='subject9000')
        )
        assert response_mock.call_args_list == [
            mocker.call(
                'https://api.github.com/search/issues',
                auth=('foo', 'bar'),
                params={
                    'q': 'hash9000 AND repo:org/repo AND is:merged AND is:pull-request',
                    'advanced_search': True,
                },
            ),
        ]

        assert candidate.model_dump() == {
            'id': 'hash9000',
            'title': 'subject9000',
            'url': 'https://github.com/org/repo/commit/hash9000',
            'user': '',
            'user_url': '',
            'labels': [],
            'body': '',
            'reviewers': [],
            'assigned_teams': set(),
        }

    async def test_get_candidates_no_pr(self, app, git_repository, mocker):
        app.configure(
            git_repository,
            caching=True,
            data={
                'github': {'user': 'foo', 'token': 'bar'},
                'jira': {'email': 'foo@bar.baz', 'token': 'bar'},
                'datadog': {'api_key': 'baz', 'app_key': 'baz'},
            },
        )

        response_mock = mocker.patch(
            'httpx.AsyncClient.get',
            return_value=Response(
                200,
                request=Request('GET', ''),
                content=json.dumps({'items': []}),
            ),
        )

        candidates = []

        async for model, index, ignore in app.github.get_candidates(
            ResponsiveNetworkClient(Static()), [GitCommit(hash='hash9000', subject='subject9000')]
        ):
            candidates.append((model, index, ignore))

        assert response_mock.call_args_list == [
            mocker.call(
                'https://api.github.com/search/issues',
                auth=('foo', 'bar'),
                params={
                    'q': 'hash9000 AND repo:org/repo AND is:merged AND is:pull-request',
                    'advanced_search': True,
                },
            ),
        ]

        assert len(candidates) == 1
        assert candidates == [
            (
                Candidate.model_construct(
                    id='hash9000',
                    title='subject9000',
                    url='https://github.com/org/repo/commit/hash9000',
                    user='',
                    labels=[],
                    body='',
                    reviewers=[],
                    assigned_teams=set(),
                ),
                0,
                0,
            )
        ]

    async def test_caching(self, app, git_repository, mocker):
        app.configure(
            git_repository,
            caching=True,
            data={
                'github': {'user': 'foo', 'token': 'bar'},
                'jira': {'email': 'foo@bar.baz', 'token': 'bar'},
                'datadog': {'api_key': 'baz', 'app_key': 'baz'},
            },
        )
        repo_cache_dir = app.cache_dir / 'github' / 'org' / 'repo'
        assert not repo_cache_dir.is_dir()

        # Candidate with no PR
        response_mock = mocker.patch(
            'httpx.AsyncClient.get',
            return_value=Response(
                200,
                request=Request('GET', ''),
                content=json.dumps({'items': []}),
            ),
        )
        candidate = await app.github.get_candidate(
            ResponsiveNetworkClient(Static()), GitCommit(hash='hash1', subject='subject1')
        )
        assert response_mock.call_args_list == [
            mocker.call(
                'https://api.github.com/search/issues',
                auth=('foo', 'bar'),
                params={'q': 'hash1 AND repo:org/repo AND is:merged AND is:pull-request', 'advanced_search': True},
            ),
        ]
        assert candidate.model_dump() == {
            'id': 'hash1',
            'title': 'subject1',
            'url': 'https://github.com/org/repo/commit/hash1',
            'user': '',
            'user_url': '',
            'labels': [],
            'body': '',
            'reviewers': [],
            'assigned_teams': set(),
        }

        # First encounter of a candidate with a PR
        response_mock = mocker.patch(
            'httpx.AsyncClient.get',
            side_effect=[
                Response(
                    200,
                    request=Request('GET', ''),
                    content=json.dumps(
                        {
                            'items': [
                                {
                                    'number': '123',
                                    'title': 'title123',
                                    'user': {'login': 'username123', 'html_url': 'https://github.com/username123'},
                                    'labels': [
                                        {'name': 'label1', 'color': '632ca6'},
                                        {'name': 'label2', 'color': '632ca6'},
                                    ],
                                    'body': 'foo\r\nbar',
                                },
                            ],
                        },
                    ),
                ),
                Response(
                    200,
                    request=Request('GET', ''),
                    content=json.dumps(
                        [
                            {
                                'user': {'login': 'username1', 'html_url': 'https://github.com/username1'},
                                'author_association': 'MEMBER',
                            },
                            {
                                'user': {'login': 'username2', 'html_url': 'https://github.com/username2'},
                                'author_association': 'COLLABORATOR',
                            },
                            {
                                'user': {'login': 'username1', 'html_url': 'https://github.com/username1'},
                                'author_association': 'MEMBER',
                            },
                        ],
                    ),
                ),
            ],
        )
        candidate = await app.github.get_candidate(
            ResponsiveNetworkClient(Static()), GitCommit(hash='hash2', subject='subject2')
        )
        assert response_mock.call_args_list == [
            mocker.call(
                'https://api.github.com/search/issues',
                auth=('foo', 'bar'),
                params={'q': 'hash2 AND repo:org/repo AND is:merged AND is:pull-request', 'advanced_search': True},
            ),
            mocker.call('https://api.github.com/repos/org/repo/pulls/123/reviews', auth=('foo', 'bar')),
        ]
        assert candidate.model_dump() == {
            'id': '123',
            'title': 'title123',
            'url': 'https://github.com/org/repo/pull/123',
            'user': 'username123',
            'user_url': 'https://github.com/username123',
            'labels': [{'name': 'label1', 'color': '632ca6'}, {'name': 'label2', 'color': '632ca6'}],
            'body': 'foo\nbar',
            'reviewers': [
                {'name': 'username1', 'association': 'member'},
                {'name': 'username2', 'association': 'collaborator'},
            ],
            'assigned_teams': set(),
        }

        # First encounter of a candidate with a PR that has already been seen
        response_mock = mocker.patch(
            'httpx.AsyncClient.get',
            return_value=Response(
                200,
                request=Request('GET', ''),
                # Only define the number to emphasize that that is all the info necessary to discern a duplicate
                content=json.dumps({'items': [{'number': '123'}]}),
            ),
        )
        candidate = await app.github.get_candidate(
            ResponsiveNetworkClient(Static()), GitCommit(hash='hash3', subject='subject3')
        )
        assert response_mock.call_args_list == [
            mocker.call(
                'https://api.github.com/search/issues',
                auth=('foo', 'bar'),
                params={'q': 'hash3 AND repo:org/repo AND is:merged AND is:pull-request', 'advanced_search': True},
            ),
        ]
        assert candidate.model_dump() == {
            'id': '123',
            'title': 'title123',
            'url': 'https://github.com/org/repo/pull/123',
            'user': 'username123',
            'user_url': 'https://github.com/username123',
            'labels': [{'name': 'label1', 'color': '632ca6'}, {'name': 'label2', 'color': '632ca6'}],
            'body': 'foo\nbar',
            'reviewers': [
                {'name': 'username1', 'association': 'member'},
                {'name': 'username2', 'association': 'collaborator'},
            ],
            'assigned_teams': set(),
        }

        assert repo_cache_dir.is_dir()
        assert sorted(entry.name for entry in repo_cache_dir.iterdir()) == ['commits', 'pull_requests']

        commits_dir = repo_cache_dir / 'commits'
        assert commits_dir.is_dir()
        assert sorted(entry.name for entry in commits_dir.iterdir()) == ['hash1', 'hash2', 'hash3']

        commit1_dir = commits_dir / 'hash1'
        assert [entry.name for entry in commit1_dir.iterdir()] == ['no_pr.json']
        assert json.loads((commit1_dir / 'no_pr.json').read_text()) == {
            'id': 'hash1',
            'title': 'subject1',
            'url': 'https://github.com/org/repo/commit/hash1',
        }

        commit2_dir = commits_dir / 'hash2'
        assert [entry.name for entry in commit2_dir.iterdir()] == ['123']
        assert not (commit2_dir / '123').read_text()

        commit3_dir = commits_dir / 'hash3'
        assert [entry.name for entry in commit3_dir.iterdir()] == ['123']
        assert not (commit3_dir / '123').read_text()

        pull_requests_dir = repo_cache_dir / 'pull_requests'
        assert pull_requests_dir.is_dir()
        assert sorted(entry.name for entry in pull_requests_dir.iterdir()) == ['123.json']

        assert json.loads((pull_requests_dir / '123.json').read_text()) == {
            'id': '123',
            'title': 'title123',
            'url': 'https://github.com/org/repo/pull/123',
            'user': 'username123',
            'user_url': 'https://github.com/username123',
            'labels': [{'name': 'label1', 'color': '632ca6'}, {'name': 'label2', 'color': '632ca6'}],
            'body': 'foo\nbar',
            'reviewers': [
                {'name': 'username1', 'association': 'member'},
                {'name': 'username2', 'association': 'collaborator'},
            ],
        }

        # Now start responding with bad status codes to ensure that caching is working
        response_mock = mocker.patch('httpx.AsyncClient.get', return_value=Response(500, request=Request('GET', '')))
        candidate = await app.github.get_candidate(
            ResponsiveNetworkClient(Static()), GitCommit(hash='hash1', subject='subject1')
        )
        assert not response_mock.call_args_list
        assert candidate.model_dump() == {
            'id': 'hash1',
            'title': 'subject1',
            'url': 'https://github.com/org/repo/commit/hash1',
            'user': '',
            'user_url': '',
            'labels': [],
            'body': '',
            'reviewers': [],
            'assigned_teams': set(),
        }
        candidate = await app.github.get_candidate(
            ResponsiveNetworkClient(Static()), GitCommit(hash='hash2', subject='subject2')
        )
        assert not response_mock.call_args_list
        assert candidate.model_dump() == {
            'id': '123',
            'title': 'title123',
            'url': 'https://github.com/org/repo/pull/123',
            'user': 'username123',
            'user_url': 'https://github.com/username123',
            'labels': [{'name': 'label1', 'color': '632ca6'}, {'name': 'label2', 'color': '632ca6'}],
            'body': 'foo\nbar',
            'reviewers': [
                {'name': 'username1', 'association': 'member'},
                {'name': 'username2', 'association': 'collaborator'},
            ],
            'assigned_teams': set(),
        }
        candidate = await app.github.get_candidate(
            ResponsiveNetworkClient(Static()), GitCommit(hash='hash3', subject='subject3')
        )
        assert not response_mock.call_args_list
        assert candidate.model_dump() == {
            'id': '123',
            'title': 'title123',
            'url': 'https://github.com/org/repo/pull/123',
            'user': 'username123',
            'user_url': 'https://github.com/username123',
            'labels': [{'name': 'label1', 'color': '632ca6'}, {'name': 'label2', 'color': '632ca6'}],
            'body': 'foo\nbar',
            'reviewers': [
                {'name': 'username1', 'association': 'member'},
                {'name': 'username2', 'association': 'collaborator'},
            ],
            'assigned_teams': set(),
        }


class TestTeamMembers:
    async def test_first_run(self, app, git_repository, mocker):
        app.configure(
            git_repository,
            caching=True,
            data={
                'github': {'user': 'foo', 'token': 'bar'},
                'jira': {'email': 'foo@bar.baz', 'token': 'bar'},
                'datadog': {'api_key': 'baz', 'app_key': 'baz'},
            },
        )

        response_mock = mocker.patch(
            'httpx.AsyncClient.get',
            return_value=Response(
                200,
                request=Request('GET', ''),
                content=json.dumps(
                    [
                        {'login': 'foo', 'type': 'User'},
                        {'login': 'bar', 'type': 'User'},
                        {'login': 'baz', 'type': 'User'},
                        {'login': 'bot', 'type': 'other'},
                    ],
                ),
            ),
        )

        team_members = await app.github.get_team_members(ResponsiveNetworkClient(Static()), 'a-team')
        assert response_mock.call_args_list == [
            mocker.call('https://api.github.com/orgs/org/teams/a-team/members', auth=('foo', 'bar')),
        ]

        assert team_members == {'foo', 'bar', 'baz'}

    async def test_caching(self, app, git_repository, mocker):
        app.configure(
            git_repository,
            caching=True,
            data={
                'github': {'user': 'foo', 'token': 'bar'},
                'jira': {'email': 'foo@bar.baz', 'token': 'bar'},
                'datadog': {'api_key': 'baz', 'app_key': 'baz'},
            },
        )
        team_members_cache_dir = app.cache_dir / 'github' / 'org' / 'repo' / 'team_members'
        assert not team_members_cache_dir.is_dir()

        response_mock = mocker.patch(
            'httpx.AsyncClient.get',
            return_value=Response(
                200,
                request=Request('GET', ''),
                content=json.dumps(
                    [
                        {'login': 'foo', 'type': 'User'},
                        {'login': 'bar', 'type': 'User'},
                        {'login': 'baz', 'type': 'User'},
                        {'login': 'bot', 'type': 'other'},
                    ],
                ),
            ),
        )

        team_members = await app.github.get_team_members(ResponsiveNetworkClient(Static()), 'a-team')
        assert response_mock.call_args_list == [
            mocker.call('https://api.github.com/orgs/org/teams/a-team/members', auth=('foo', 'bar')),
        ]

        assert team_members == {'foo', 'bar', 'baz'}

        assert team_members_cache_dir.is_dir()
        entries = list(team_members_cache_dir.iterdir())
        assert len(entries) == 1

        members_file = entries[0]
        assert members_file.name == 'a-team.txt'
        assert set(members_file.read_text().splitlines()) == team_members

        response_mock = mocker.patch('httpx.AsyncClient.get', return_value=Response(500, request=Request('GET', '')))

        team_members = await app.github.get_team_members(ResponsiveNetworkClient(Static()), 'a-team')
        assert not response_mock.call_args_list

        assert team_members == {'foo', 'bar', 'baz'}

    async def test_refresh_invalidates_cache(self, app, git_repository, mocker):
        app.configure(
            git_repository,
            caching=True,
            data={
                'github': {'user': 'foo', 'token': 'bar'},
                'jira': {'email': 'foo@bar.baz', 'token': 'bar'},
                'datadog': {'api_key': 'baz', 'app_key': 'baz'},
            },
        )
        team_members_cache_dir = app.cache_dir / 'github' / 'org' / 'repo' / 'team_members'
        assert not team_members_cache_dir.is_dir()

        response_mock = mocker.patch(
            'httpx.AsyncClient.get',
            return_value=Response(
                200,
                request=Request('GET', ''),
                content=json.dumps(
                    [
                        {'login': 'foo', 'type': 'User'},
                        {'login': 'bar', 'type': 'User'},
                        {'login': 'baz', 'type': 'User'},
                        {'login': 'bot', 'type': 'other'},
                    ],
                ),
            ),
        )

        team_members = await app.github.get_team_members(ResponsiveNetworkClient(Static()), 'a-team')
        assert response_mock.call_args_list == [
            mocker.call('https://api.github.com/orgs/org/teams/a-team/members', auth=('foo', 'bar')),
        ]

        assert team_members == {'foo', 'bar', 'baz'}

        assert team_members_cache_dir.is_dir()
        entries = list(team_members_cache_dir.iterdir())
        assert len(entries) == 1

        members_file = entries[0]
        assert members_file.name == 'a-team.txt'
        assert set(members_file.read_text().splitlines()) == team_members

        response_mock = mocker.patch(
            'httpx.AsyncClient.get',
            return_value=Response(
                200,
                request=Request('GET', ''),
                content=json.dumps(
                    [
                        {'login': 'foobarbaz', 'type': 'User'},
                    ],
                ),
            ),
        )

        team_members = await app.github.get_team_members(ResponsiveNetworkClient(Static()), 'a-team', refresh=True)
        assert response_mock.call_args_list == [
            mocker.call('https://api.github.com/orgs/org/teams/a-team/members', auth=('foo', 'bar')),
        ]

        assert team_members == {'foobarbaz'}


async def test_rate_limit_handling(app, git_repository, mocker):
    app.configure(
        git_repository,
        caching=True,
        data={
            'github': {'user': 'foo', 'token': 'bar'},
            'jira': {'email': 'foo@bar.baz', 'token': 'bar'},
            'datadog': {'api_key': 'baz', 'app_key': 'baz'},
        },
    )

    start = time.time()
    response_mock = mocker.patch(
        'httpx.AsyncClient.get',
        side_effect=[
            Response(
                200,
                request=Request('GET', ''),
                content=json.dumps(
                    {
                        'items': [
                            {
                                'number': '123',
                                'title': 'title123',
                                'user': {'login': 'username123', 'html_url': 'https://github.com/username123'},
                                'labels': [
                                    {'name': 'label1', 'color': '632ca6'},
                                    {'name': 'label2', 'color': '632ca6'},
                                ],
                                'body': 'foo\r\nbar',
                            },
                        ],
                    },
                ),
            ),
            Response(
                403,
                headers={'X-RateLimit-Remaining': '0', 'X-RateLimit-Reset': f'{start + 1}'},
            ),
            Response(
                200,
                request=Request('GET', ''),
                content=json.dumps(
                    [
                        {
                            'user': {'login': 'username1', 'html_url': 'https://github.com/username1'},
                            'author_association': 'MEMBER',
                        },
                        {
                            'user': {'login': 'username2', 'html_url': 'https://github.com/username2'},
                            'author_association': 'COLLABORATOR',
                        },
                        {
                            'user': {'login': 'username1', 'html_url': 'https://github.com/username1'},
                            'author_association': 'MEMBER',
                        },
                    ],
                ),
            ),
        ],
    )
    candidate = await app.github.get_candidate(
        ResponsiveNetworkClient(Static()), GitCommit(hash='hash9000', subject='subject9000')
    )
    assert time.time() - start >= 1

    assert response_mock.call_args_list == [
        mocker.call(
            'https://api.github.com/search/issues',
            auth=('foo', 'bar'),
            params={'q': 'hash9000 AND repo:org/repo AND is:merged AND is:pull-request', 'advanced_search': True},
        ),
        mocker.call('https://api.github.com/repos/org/repo/pulls/123/reviews', auth=('foo', 'bar')),
        mocker.call('https://api.github.com/repos/org/repo/pulls/123/reviews', auth=('foo', 'bar')),
    ]
    assert candidate.model_dump() == {
        'id': '123',
        'title': 'title123',
        'url': 'https://github.com/org/repo/pull/123',
        'user': 'username123',
        'user_url': 'https://github.com/username123',
        'labels': [{'name': 'label1', 'color': '632ca6'}, {'name': 'label2', 'color': '632ca6'}],
        'body': 'foo\nbar',
        'reviewers': [
            {'name': 'username1', 'association': 'member'},
            {'name': 'username2', 'association': 'collaborator'},
        ],
        'assigned_teams': set(),
    }


class TestAuthorTeam:
    @pytest.fixture
    def teams(self):
        return {
            'foo': TeamConfig(
                jira_project='FOO',
                jira_issue_type='Task',
                jira_statuses=['TODO'],
                github_team='foo-team',
                github_labels=['foo-label'],
            ),
            'bar': TeamConfig(
                jira_project='BAR',
                jira_issue_type='Task',
                jira_statuses=['TODO'],
                github_team='bar-team',
                github_labels=['bar-label'],
            ),
        }

    async def test_author_in_first_team(self, app, git_repository, mocker, teams):
        app.configure(
            git_repository,
            caching=True,
            data={
                'github': {'user': 'foo', 'token': 'bar'},
                'jira': {'email': 'foo@bar.baz', 'token': 'bar'},
                'datadog': {'api_key': 'baz', 'app_key': 'baz'},
            },
        )

        mocker.patch(
            'httpx.AsyncClient.get',
            return_value=Response(
                200,
                request=Request('GET', ''),
                content=json.dumps(
                    [
                        {'login': 'alice', 'type': 'User'},
                        {'login': 'bob', 'type': 'User'},
                    ]
                ),
            ),
        )

        result = await app.github.get_author_team(ResponsiveNetworkClient(Static()), 'alice', teams)
        assert result == 'foo'

    async def test_author_in_second_team(self, app, git_repository, mocker, teams):
        app.configure(
            git_repository,
            caching=True,
            data={
                'github': {'user': 'foo', 'token': 'bar'},
                'jira': {'email': 'foo@bar.baz', 'token': 'bar'},
                'datadog': {'api_key': 'baz', 'app_key': 'baz'},
            },
        )

        mocker.patch(
            'httpx.AsyncClient.get',
            side_effect=[
                Response(
                    200,
                    request=Request('GET', ''),
                    content=json.dumps([{'login': 'alice', 'type': 'User'}]),
                ),
                Response(
                    200,
                    request=Request('GET', ''),
                    content=json.dumps([{'login': 'charlie', 'type': 'User'}]),
                ),
            ],
        )

        result = await app.github.get_author_team(ResponsiveNetworkClient(Static()), 'charlie', teams)
        assert result == 'bar'

    async def test_author_not_in_any_team(self, app, git_repository, mocker, teams):
        app.configure(
            git_repository,
            caching=True,
            data={
                'github': {'user': 'foo', 'token': 'bar'},
                'jira': {'email': 'foo@bar.baz', 'token': 'bar'},
                'datadog': {'api_key': 'baz', 'app_key': 'baz'},
            },
        )

        mocker.patch(
            'httpx.AsyncClient.get',
            side_effect=[
                Response(
                    200,
                    request=Request('GET', ''),
                    content=json.dumps([{'login': 'alice', 'type': 'User'}]),
                ),
                Response(
                    200,
                    request=Request('GET', ''),
                    content=json.dumps([{'login': 'bob', 'type': 'User'}]),
                ),
            ],
        )

        result = await app.github.get_author_team(ResponsiveNetworkClient(Static()), 'unknown-user', teams)
        assert result is None

    async def test_author_excluded_from_first_team(self, app, git_repository, mocker, teams):
        app.configure(
            git_repository,
            caching=True,
            data={
                'github': {'user': 'foo', 'token': 'bar'},
                'jira': {'email': 'foo@bar.baz', 'token': 'bar'},
                'datadog': {'api_key': 'baz', 'app_key': 'baz'},
            },
        )
        teams['foo'].exclude_members = ['alice']

        mocker.patch(
            'httpx.AsyncClient.get',
            return_value=Response(
                200,
                request=Request('GET', ''),
                content=json.dumps([{'login': 'alice', 'type': 'User'}]),
            ),
        )

        result = await app.github.get_author_team(ResponsiveNetworkClient(Static()), 'alice', teams)
        assert result == 'bar'

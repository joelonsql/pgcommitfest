from datetime import datetime

import pytest

from pgcommitfest.commitfest.models import (
    BugfixTriage,
    Patch,
    PatchHistory,
    PatchOnCommitFest,
    Tag,
)
from pgcommitfest.mailqueue.models import QueuedMail

pytestmark = pytest.mark.django_db(transaction=True)


def test_bugfix_assessment(client, commitfests, alice):
    open_cf = commitfests["open"]
    bugfix, _ = Tag.objects.get_or_create(name="Bugfix")
    patch = Patch.objects.create(name="Reported patch")
    unknown = Patch.objects.create(name="Unassessed patch")
    for item in (patch, unknown):
        item.tags.add(bugfix)
        PatchOnCommitFest.objects.create(
            patch=item, commitfest=open_cf, enterdate=datetime.now()
        )

    url = f"/patch/{patch.pk}/triage/"
    assert client.get(url).status_code == 302
    client.force_login(alice)
    assert client.get(url).status_code == 200
    assert client.post(url, {}).status_code == 200
    assert client.post(url, {"likelihood": "impossible"}).status_code == 200
    assert not BugfixTriage.objects.exists()
    assert (
        client.post(
            url,
            {"likelihood": "low", "severity": "high", "severity_details": "Wrong rows"},
        ).status_code
        == 302
    )
    assert PatchHistory.objects.filter(
        patch=patch, what="Updated bugfix triage"
    ).exists()
    assert not QueuedMail.objects.exists()
    assert not patch.bugfix_triage.has_production_report
    response = client.get(f"/patch/{patch.pk}/")
    assert b"Wrong rows" in response.content
    assert b"No known report" in response.content

    params = {"tag": bugfix.pk, "severity": "high", "production": "no"}
    patches = client.get(f"/{open_cf.pk}/", params).context["patches"]
    assert [row["id"] for row in patches] == [patch.pk]
    params = {"tag": bugfix.pk, "assessment": "unassessed"}
    patches = client.get(f"/{open_cf.pk}/", params).context["patches"]
    assert [row["id"] for row in patches] == [unknown.pk]

    patch.tags.remove(bugfix)
    assert client.post(url, {}).status_code == 404
    assert b"Wrong rows" not in client.get(f"/patch/{patch.pk}/").content
    patch.tags.add(bugfix)
    assert b"Wrong rows" in client.get(f"/patch/{patch.pk}/").content


def test_bugfix_triage_columns_sort_in_both_directions(client, commitfests):
    open_cf = commitfests["open"]
    bugfix, _ = Tag.objects.get_or_create(name="Bugfix")
    patches = {}
    for name in ("low_likelihood", "high_likelihood", "medium", "unknown", "unassessed"):
        patch = Patch.objects.create(name=name)
        patch.tags.add(bugfix)
        PatchOnCommitFest.objects.create(
            patch=patch, commitfest=open_cf, enterdate=datetime.now()
        )
        patches[name] = patch

    BugfixTriage.objects.create(
        patch=patches["low_likelihood"],
        has_production_report=False,
        likelihood="low",
        severity="high",
    )
    BugfixTriage.objects.create(
        patch=patches["high_likelihood"],
        has_production_report=True,
        likelihood="high",
        severity="low",
    )
    BugfixTriage.objects.create(
        patch=patches["medium"],
        has_production_report=False,
        likelihood="medium",
        severity="medium",
    )
    BugfixTriage.objects.create(patch=patches["unknown"])

    expected = {
        10: ("high_likelihood", "low_likelihood", "medium", "unknown", "unassessed"),
        -10: ("low_likelihood", "medium", "unknown", "high_likelihood", "unassessed"),
        11: ("high_likelihood", "medium", "low_likelihood", "unknown", "unassessed"),
        -11: ("low_likelihood", "medium", "high_likelihood", "unknown", "unassessed"),
        12: ("low_likelihood", "medium", "high_likelihood", "unknown", "unassessed"),
        -12: ("high_likelihood", "medium", "low_likelihood", "unknown", "unassessed"),
    }
    for sortkey, names in expected.items():
        response = client.get(
            f"/{open_cf.pk}/", {"tag": bugfix.pk, "sortkey": sortkey}
        )
        assert response.status_code == 200
        assert [row["id"] for row in response.context["patches"]] == [
            patches[name].pk for name in names
        ]
        for column in (10, 11, 12):
            assert f"sortpatches({column})".encode() in response.content

    # Triage sort keys are not available without the Bugfix filter.
    assert client.get(f"/{open_cf.pk}/", {"sortkey": 10}).status_code == 302

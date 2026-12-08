from datetime import datetime

import pytest

from pgcommitfest.commitfest.models import (
    BugfixTriage,
    Patch,
    PatchOnCommitFest,
    Tag,
)

pytestmark = pytest.mark.django_db(transaction=True)


def test_bugfix_overview_places_active_patches_and_keeps_unrated_visible(client, commitfests):
    bugfix, _ = Tag.objects.get_or_create(name="Bugfix")
    other, _ = Tag.objects.get_or_create(name="Feature")

    def add_patch(name, cf, tag, status=PatchOnCommitFest.STATUS_REVIEW):
        patch = Patch.objects.create(name=name)
        patch.tags.add(tag)
        PatchOnCommitFest.objects.create(
            patch=patch,
            commitfest=cf,
            enterdate=datetime.now(),
            leavedate=datetime.now() if status == PatchOnCommitFest.STATUS_MOVED else None,
            status=status,
        )
        return patch

    reported = add_patch(
        "Reported in production",
        commitfests["in_progress"],
        bugfix,
        PatchOnCommitFest.STATUS_COMMITTER,
    )
    BugfixTriage.objects.create(
        patch=reported,
        has_production_report=True,
        likelihood="high",
        severity="high",
    )
    unreported = add_patch("No known report", commitfests["open"], bugfix)
    BugfixTriage.objects.create(
        patch=unreported,
        likelihood="low",
        severity="medium",
    )
    unrated = add_patch("Unrated Bugfix", commitfests["draft"], bugfix)
    add_patch("Not a Bugfix", commitfests["open"], other)
    add_patch("Closed CF Bugfix", commitfests["recent_previous"], bugfix)
    moved = add_patch(
        "Moved out of the active CF",
        commitfests["open"],
        bugfix,
        PatchOnCommitFest.STATUS_MOVED,
    )
    add_patch(
        "Moved out of Draft",
        commitfests["draft"],
        bugfix,
        PatchOnCommitFest.STATUS_MOVED,
    )

    response = client.get("/bugfix-overview/")
    assert response.status_code == 200
    assert response.context["total"] == 4
    cells = {
        (cell["severity"], cell["likelihood"]): [patch["id"] for patch in cell["patches"]]
        for cell in response.context["cells"]
    }
    assert len(cells) == 9
    assert cells["high", "high"] == [reported.pk]
    assert cells["medium", "low"] == [unreported.pk]
    assert [patch["id"] for patch in response.context["unrated"]] == [moved.pk, unrated.pk]
    assert response.context["marker_details"][reported.pk]["Production report"] == "Reported"
    assert response.context["marker_details"][unreported.pk]["Production report"] == "No known report"
    assert response.context["marker_details"][unrated.pk]["Production report"] == "Unassessed"
    assert f'href="/patch/{reported.pk}/"'.encode() in response.content
    assert b"bugfix-marker--reported" in response.content
    assert b"bugfix-marker--unassessed" in response.content
    assert b"Ready for Committer" in response.content
    assert b"Moved to different CF" in response.content
    assert b"Bugfix overview" in response.content

    draft_only = client.get("/bugfix-overview/", {"cf": commitfests["draft"].pk})
    assert draft_only.status_code == 200
    assert draft_only.context["total"] == 1
    assert [patch["id"] for patch in draft_only.context["unrated"]] == [unrated.pk]

    extra_filter = client.get("/bugfix-overview/", {"status": 999, "tag": 999})
    assert extra_filter.context["total"] == 4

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
            leavedate=(
                datetime.now() if status not in PatchOnCommitFest.OPEN_STATUSES else None
            ),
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
    same_status = add_patch(
        "Another ready patch", commitfests["in_progress"], bugfix, PatchOnCommitFest.STATUS_COMMITTER
    )
    BugfixTriage.objects.create(patch=same_status, likelihood="high", severity="high")
    another_status = add_patch("Needs review at high-high", commitfests["open"], bugfix)
    BugfixTriage.objects.create(patch=another_status, likelihood="high", severity="high")
    unreported = add_patch("No known report", commitfests["open"], bugfix)
    BugfixTriage.objects.create(
        patch=unreported,
        likelihood="low",
        severity="medium",
    )
    rejected = add_patch(
        "Rejected Bugfix", commitfests["open"], bugfix, PatchOnCommitFest.STATUS_REJECTED
    )
    withdrawn = add_patch(
        "Withdrawn Bugfix", commitfests["open"], bugfix, PatchOnCommitFest.STATUS_WITHDRAWN
    )
    for patch in (rejected, withdrawn):
        BugfixTriage.objects.create(patch=patch, likelihood="low", severity="medium")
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
    assert response.context["total"] == 8
    cells = {
        (cell["severity"], cell["likelihood"]): cell
        for cell in response.context["cells"]
    }
    assert len(cells) == 9
    assert cells["high", "high"]["count"] == 3
    assert cells["medium", "low"]["count"] == 3
    assert sum(cell["count"] for cell in cells.values()) + response.context["unrated_count"] == 8
    groups = response.context["group_details"]
    ready = groups[f"high|high|{PatchOnCommitFest.STATUS_COMMITTER}"]
    assert ready["count"] == 2
    assert {patch["id"] for patch in ready["patches"]} == {reported.pk, same_status.pk}
    assert ready["patches"][0]["url"] == f"/patch/{reported.pk}/"
    assert ready["patches"][0]["Reported in production"] == "YES"
    assert ready["patches"][1]["Reported in production"] == "NO"
    assert len(ready["patches"][0]) == 18  # ID, URL, 15 list columns, and Commitfest
    assert groups[f"high|high|{PatchOnCommitFest.STATUS_REVIEW}"]["count"] == 1
    assert groups[f"medium|low|{PatchOnCommitFest.STATUS_REJECTED}"]["count"] == 1
    assert groups[f"medium|low|{PatchOnCommitFest.STATUS_WITHDRAWN}"]["count"] == 1
    assert response.context["unrated_count"] == 2
    assert groups[f"unrated|{PatchOnCommitFest.STATUS_MOVED}"]["patches"][0]["id"] == moved.pk
    assert groups[f"unrated|{PatchOnCommitFest.STATUS_REVIEW}"]["patches"][0]["id"] == unrated.pk
    assert (
        groups[f"unrated|{PatchOnCommitFest.STATUS_REVIEW}"]["patches"][0][
            "Reported in production"
        ]
        == "NO"
    )
    assert b"Ready for Committer" in response.content
    assert b"Moved to different CF" in response.content
    assert b"Bugfix overview" in response.content
    assert response.content.count(b"data-group-key=") == len(groups)
    assert b'data-status="Ready for Committer"' in response.content
    assert b'id="bugfix-group-dialog"' in response.content

    draft_only = client.get("/bugfix-overview/", {"cf": commitfests["draft"].pk})
    assert draft_only.status_code == 200
    assert draft_only.context["total"] == 1
    assert draft_only.context["unrated_count"] == 1
    assert draft_only.context["group_details"][f"unrated|{PatchOnCommitFest.STATUS_REVIEW}"]["patches"][0]["id"] == unrated.pk

    extra_filter = client.get("/bugfix-overview/", {"status": 999, "tag": 999})
    assert extra_filter.context["total"] == 8

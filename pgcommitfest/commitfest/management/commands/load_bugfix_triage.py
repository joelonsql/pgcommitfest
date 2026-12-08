"""Import sourced, provisional Bugfix triage assessments."""

import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from pgcommitfest.commitfest.models import BugfixTriage, Patch, Tag


DETAIL_FIELDS = (
    "production_report_details",
    "likelihood_details",
    "severity_details",
)
LEVELS = {"", "low", "medium", "high"}


class Command(BaseCommand):
    help = "Load sourced Bugfix triage assessments from a JSON file"

    def add_arguments(self, parser):
        parser.add_argument("file", type=Path)
        parser.add_argument(
            "--check", action="store_true", help="Validate without changing the database"
        )

    def handle(self, *args, **options):
        path = options["file"]
        try:
            rows = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise CommandError(f"Cannot read {path}: {exc}") from exc
        if not isinstance(rows, list):
            raise CommandError("Expected a JSON array of assessments")

        ids = [row.get("id") for row in rows if isinstance(row, dict)]
        if (
            len(ids) != len(rows)
            or any(type(patch_id) is not int for patch_id in ids)
            or len(ids) != len(set(ids))
        ):
            raise CommandError("Assessments must be objects with distinct IDs")

        patches = Patch.objects.filter(pk__in=ids).prefetch_related("tags")
        by_id = {patch.pk: patch for patch in patches}
        bugfix_id = Tag.objects.get(name="Bugfix").pk
        for row in rows:
            patch_id = row["id"]
            patch = by_id.get(patch_id)
            if patch is None:
                raise CommandError(f"Patch {patch_id} does not exist")
            if not any(tag.pk == bugfix_id for tag in patch.tags.all()):
                raise CommandError(f"Patch {patch_id} is not tagged Bugfix")
            if type(row.get("has_production_report")) is not bool:
                raise CommandError(f"Patch {patch_id} needs a boolean production report value")
            for field in DETAIL_FIELDS:
                if not isinstance(row.get(field), str) or not row[field].strip():
                    raise CommandError(f"Patch {patch_id} needs {field}")
            for field in ("likelihood", "severity"):
                if not isinstance(row.get(field), str) or row[field] not in LEVELS:
                    raise CommandError(f"Patch {patch_id} has invalid {field}")
            urls = row.get("source_urls")
            if not isinstance(urls, list) or not urls or not all(
                isinstance(url, str) and url.startswith("https://") for url in urls
            ):
                raise CommandError(f"Patch {patch_id} needs public source URLs")
            if "needs_human_review" in row:
                if type(row["needs_human_review"]) is not bool:
                    raise CommandError(f"Patch {patch_id} needs a boolean review flag")
                if row["needs_human_review"] and not (
                    isinstance(row.get("review_notes"), str)
                    and row["review_notes"].strip()
                ):
                    raise CommandError(f"Patch {patch_id} needs a review note")

        if options["check"]:
            self.stdout.write(f"Validated {len(rows)} assessments")
            return

        created = 0
        with transaction.atomic():
            for row in rows:
                details = row["production_report_details"]
                source = row["source_urls"][0]
                if source not in details:
                    details = f"{details}\nSource: {source}"
                severity_details = row["severity_details"]
                if row.get("needs_human_review"):
                    note = row["review_notes"].strip()
                    if note not in severity_details:
                        severity_details = f"{severity_details}\nNeeds human review: {note}"
                _, was_created = BugfixTriage.objects.update_or_create(
                    patch=by_id[row["id"]],
                    defaults={
                        "has_production_report": row["has_production_report"],
                        "production_report_details": details,
                        "likelihood": row["likelihood"],
                        "likelihood_details": row["likelihood_details"],
                        "severity": row["severity"],
                        "severity_details": severity_details,
                    },
                )
                created += was_created
        self.stdout.write(
            f"Loaded {len(rows)} assessments ({created} new, {len(rows) - created} updated)"
        )

from django.conf import settings

from .models import CommitFest


def global_context(request):
    """Add global context variables available in all templates."""
    cfs = CommitFest.relevant_commitfests()
    return {
        "current_cf": cfs.get("in_progress") or cfs.get("open"),
        "open_cf": cfs.get("open"),
        "is_bugfix_triage_demo": getattr(settings, "BUGFIX_TRIAGE_DEMO", False),
    }

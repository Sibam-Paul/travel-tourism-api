# apps/catalog/validators.py
from apps.catalog.models import TourPackage


def find_timeline_conflict(
    *,
    agency_id: int,
    destination_id: int,
    available_months: list[str],
    exclude_package_id: int | None = None,
) -> tuple[TourPackage, list[str]] | None:
    """
    Returns (conflicting_package, overlapping_months) if this agency already runs
    an active plan in the SAME destination during any of the requested months.
    Plans in DIFFERENT destinations never conflict.
    """
    requested = {m.strip() for m in available_months if m and m.strip()}
    if not requested:
        return None

    qs = TourPackage.objects.filter(
        agency_id=agency_id,
        destination_id=destination_id,
        is_active=True,
    )
    if exclude_package_id is not None:
        qs = qs.exclude(pk=exclude_package_id)

    for existing in qs.only("id", "title", "available_months"):
        existing_months = {m.strip() for m in (existing.available_months or []) if m}
        overlap = sorted(requested & existing_months)
        if overlap:
            return existing, overlap

    return None
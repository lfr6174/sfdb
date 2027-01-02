"""The name of every filter option, and how many works it would show."""

from django.db.models import Count

from .filters import WorkFilter
from .models import (
    EncodingLevel,
    Language,
    PublicationMediaType,
    Work,
    WorkGenre,
    WorkLength,
    WorkProvenance,
)

CHOICES = {
    "genre": WorkGenre,
    "work_length": WorkLength,
    "provenance": WorkProvenance,
    "language": Language,
    "encoding_level": EncodingLevel,
}

# Print is left out: nearly every work has it.
MEDIA = [choice for choice in PublicationMediaType.choices if choice[0] != PublicationMediaType.PRINT]


def get_facets(params, works):
    """Count the options for the current filters. `works` are the works matching the search box."""

    def matching(ignored=None):
        # Options in one group mean "or", so the group's own choice must not change its numbers.
        others = {name: value for name, value in params.items() if name != ignored}
        return Work.objects.filter(pk__in=WorkFilter(others, queryset=works).qs.values("pk"))

    def count_by(field, queryset):
        return dict(queryset.values_list(field).annotate(Count("pk", distinct=True)))

    def options(choices, counts):
        return [{"value": value, "label": label, "count": counts.get(value, 0)} for value, label in choices]

    facets = {name: options(choices.choices, count_by(name, matching(name))) for name, choices in CHOICES.items()}

    facets["media"] = options(MEDIA, count_by("manifestations__publication__media", matching("media")))

    # Selected concepts mean "and", so these count within the current result.
    facets["concept"] = count_by("concepts__slug", matching().filter(concepts__isnull=False))
    return facets

from datetime import MAXYEAR, MINYEAR

import django_filters
from django.db.models import BigIntegerField, Count

from .models import Work


class CharInFilter(django_filters.BaseInFilter, django_filters.CharFilter):
    pass


class NumberInFilter(django_filters.BaseInFilter, django_filters.NumberFilter):
    pass


class YearFilter(django_filters.NumberFilter):
    """Clamps to the years a date can hold, so year 99999 finds nothing instead of crashing."""

    def filter(self, qs, value):
        if value is not None:
            value = int(min(max(value, MINYEAR), MAXYEAR))
        return super().filter(qs, value)


# Larger ids would crash the query; the API answers 400 instead.
ID_RANGE = {"min_value": 1, "max_value": BigIntegerField.MAX_BIGINT}


class WorkFilter(django_filters.FilterSet):
    """Advanced Faceted Search Filter for Work. Supports exact matches and year ranges."""

    year_min = YearFilter(field_name="ori_date__year", lookup_expr="gte")
    year_max = YearFilter(field_name="ori_date__year", lookup_expr="lte")
    concept = CharInFilter(method="filter_has_every_concept")
    concept_not = CharInFilter(field_name="concepts__slug", lookup_expr="in", exclude=True)
    # The live frontend still sends ids. Remove once it uses `concept`, which takes slugs.
    concepts_in = django_filters.CharFilter(method="filter_concepts_include")
    media = CharInFilter(field_name="manifestations__publication__media", lookup_expr="in", distinct=True)

    genre = CharInFilter(lookup_expr="in")
    work_length = CharInFilter(lookup_expr="in")
    provenance = CharInFilter(lookup_expr="in")
    language = CharInFilter(lookup_expr="in")
    encoding_level = CharInFilter(lookup_expr="in")
    publication = NumberInFilter(
        field_name="manifestations__publication__id", lookup_expr="in", distinct=True, **ID_RANGE
    )
    publication_name = django_filters.CharFilter(
        field_name="manifestations__publication__title", lookup_expr="icontains", distinct=True
    )
    publication_series = django_filters.NumberFilter(
        field_name="manifestations__publication__series__id", lookup_expr="exact", distinct=True, **ID_RANGE
    )
    publisher = django_filters.NumberFilter(
        field_name="manifestations__publication__publisher__id", lookup_expr="exact", distinct=True, **ID_RANGE
    )
    catalogue = django_filters.CharFilter(
        field_name="work_catalogues__catalogue__title", lookup_expr="exact", distinct=True
    )
    cycle = django_filters.NumberFilter(**ID_RANGE)

    class Meta:
        model = Work
        fields = []

    def filter_has_every_concept(self, queryset, _name, slugs):
        for slug in slugs[:20]:
            queryset = queryset.filter(concepts__slug=slug)
        return queryset

    def filter_concepts_include(self, queryset, _name, value):
        """
        Ensure the work contains ALL the specified concept IDs (AND logic).
        """
        if not value:
            return queryset

        # isdecimal() rather than isdigit(), which accepts "²" although int() does not.
        ids = {int(c_id) for c_id in value.split(",") if c_id.isdecimal() and len(c_id) < 19}
        concept_ids = list(ids)[:20]
        if not concept_ids:
            return queryset

        return (
            queryset.filter(concepts__id__in=concept_ids)
            .annotate(matching_concepts=Count("concepts", distinct=True))
            .filter(matching_concepts=len(concept_ids))
        )

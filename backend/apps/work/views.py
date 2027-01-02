from django.db.models import F, Prefetch
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.filters import LimitedSearchFilter, NullsLastOrderingFilter

from .facets import get_facets
from .filters import WorkFilter
from .models import Catalogue, Manifestation, Role, Work, WorkCatalogue, WorkRelation
from .serializers import (
    CatalogueBriefSerializer,
    RoleSerializer,
    WorkDetailSerializer,
    WorkListSerializer,
)


class CatalogueViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Catalogue.objects.order_by("catalogue_type", "title")
    serializer_class = CatalogueBriefSerializer
    pagination_class = None


class RoleViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Role.objects.all()
    serializer_class = RoleSerializer
    pagination_class = None


class WorkViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = WorkDetailSerializer
    filter_backends = [DjangoFilterBackend, LimitedSearchFilter, NullsLastOrderingFilter]
    filterset_class = WorkFilter
    search_fields = [
        "title",
        "publications__title",
        "contributions__agent__name",
        "contributions__agent__aliases__name",
    ]
    ordering_fields = ["ori_date", "title", "created_at", "updated_at"]

    def get_queryset(self):
        qs = Work.objects.select_related("cycle").order_by(F("ori_date").desc(nulls_last=True), "title").distinct()

        if self.action == "list":
            return qs.prefetch_related("contributions__agent", "contributions__role", "work_concepts__concept")

        return qs.prefetch_related(
            "contributions__agent",
            "contributions__role",
            "work_concepts__concept",
            Prefetch(
                "rels_as_subject",
                queryset=WorkRelation.objects.select_related("object_work"),
                to_attr="prefetched_rels_as_subject",
            ),
            Prefetch(
                "rels_as_object",
                queryset=WorkRelation.objects.select_related("subject_work"),
                to_attr="prefetched_rels_as_object",
            ),
            Prefetch(
                "manifestations",
                queryset=Manifestation.objects.select_related("publication__publisher").prefetch_related(
                    "publication__series_publications__series",
                    "publication__contributions__agent",
                    "publication__contributions__role",
                    "contributions__agent",
                    "contributions__role",
                ),
                to_attr="prefetched_manifestations",
            ),
            Prefetch(
                "work_catalogues",
                queryset=WorkCatalogue.objects.select_related("catalogue", "category"),
            ),
        )

    @action(detail=False)
    def facets(self, request):
        """Options for the filter sidebar. Takes the same parameters as the list."""
        works = LimitedSearchFilter().filter_queryset(request, Work.objects.all(), self)
        return Response(get_facets(request.query_params, works))

    def get_serializer_class(self):
        if self.action == "list":
            return WorkListSerializer
        return WorkDetailSerializer

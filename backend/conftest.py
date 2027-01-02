from datetime import date
from types import SimpleNamespace

import pytest
from django.core.cache import cache
from django_otp import DEVICE_ID_SESSION_KEY
from django_otp.plugins.otp_static.models import StaticDevice
from rest_framework.test import APIClient

from apps.agent.models import Agent, AgentAlias
from apps.commit.models import Commit, CommitScale, CommitType, Contributor
from apps.concept.models import Concept
from apps.core.models import SiteSetting
from apps.post.models import Page, Post, PostType
from apps.work import models as work


@pytest.fixture(autouse=True)
def clear_throttle_counts():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def api_client():
    """Protects against: Test code duplication for DRF APIClient."""
    return APIClient()


@pytest.fixture
def staff(client, admin_user):
    """A browser logged in to the admin. Two-factor is passed too, as production requires it."""
    device = StaticDevice.objects.create(user=admin_user, name="test")
    client.force_login(admin_user)
    session = client.session
    session[DEVICE_ID_SESSION_KEY] = device.persistent_id
    session.save()
    return client


@pytest.fixture
def library(db):
    """One record of every kind, linked together. Every internal note says PRIVATE."""
    note = {"note": "PRIVATE"}
    author = Agent.objects.create(name="黃海", agent_type=Agent.AgentType.PERSON, **note)
    AgentAlias.objects.create(agent=author, name="黃炳煌")
    publisher = Agent.objects.create(name="出版社", agent_type=Agent.AgentType.ORGANIZATION, **note)
    role = work.Role.objects.create(code="author", noun="作者", verb="著")
    concept = Concept.objects.create(name="機器人", slug="robots", **note)
    cycle = work.Cycle.objects.create(title="系列", **note)

    story = work.Work.objects.create(
        title="短篇",
        genre=work.WorkGenre.NOVEL,
        work_length=work.WorkLength.SHORT,
        provenance=work.WorkProvenance.ORIGINAL,
        ori_date=date(2020, 5, 17),
        ori_date_precision=work.DatePrecision.DAY,
        cycle=cycle,
        cycle_order=1,
        **note,
    )
    novel = work.Work.objects.create(
        title="長篇",
        genre=work.WorkGenre.NOVEL,
        work_length=work.WorkLength.LONG,
        provenance=work.WorkProvenance.ORIGINAL,
        **note,
    )

    series = work.Series.objects.create(title="叢書", publisher=publisher, **note)
    book = work.Publication.objects.create(
        title="短篇集", publisher=publisher, source=work.PublicationSource.BOOK, pub_date=date(2021, 1, 1), **note
    )
    work.SeriesPublication.objects.create(series=series, publication=book, code="1")
    work.PublicationAgent.objects.create(publication=book, agent=author, role=role)
    manifestation = work.Manifestation.objects.create(work=story, publication=book)
    work.ManifestationAgent.objects.create(manifestation=manifestation, agent=author, role=role)

    award = work.Catalogue.objects.create(title="文學獎", catalogue_type=work.CatalogueType.AWARD)
    category = work.Category.objects.create(catalogue=award, name="小說組")

    links = {
        "author": work.WorkAgent.objects.create(work=story, agent=author, role=role),
        "concept": work.WorkConcept.objects.create(work=story, concept=concept),
        "publication": manifestation,
        "award": work.WorkCatalogue.objects.create(
            work=story, catalogue=award, category=category, year=2021, result="首獎", **note
        ),
        "relation": work.WorkRelation.objects.create(
            subject_work=story, object_work=novel, kind=work.RelationKind.RELATED, **note
        ),
    }

    SiteSetting.objects.create(key="contact", value="https://example.com", is_active=True)
    Post.objects.create(post_type=PostType.ANNOUNCEMENT, title="公告", body="內文")
    Page.objects.create(slug="about", title="關於", body="內文")
    contributor = Contributor.objects.create(name="貢獻者")
    Commit.objects.create(
        contributor=contributor,
        title="登錄",
        commit_type=CommitType.values[0],
        scale=CommitScale.values[0],
        contributed_on=date(2026, 1, 1),
    )
    return SimpleNamespace(author=author, concept=concept, story=story, novel=novel, links=links)

"""The admin has no other safety net: a broken page is only noticed while entering data."""

from datetime import date

import pytest
from django import forms
from django.apps import apps
from django.contrib import admin
from django.urls import reverse

from apps.agent.models import Agent
from apps.concept.models import Concept
from apps.work.models import Catalogue, Publication, RelationKind, Work, WorkRelation

LOCAL_APPS = ("agent", "commit", "concept", "core", "post", "work")
ADMIN_MODELS = [model for model in admin.site._registry if model._meta.app_label in LOCAL_APPS]


def admin_url(model, page, *args):
    return reverse(f"admin:{model._meta.app_label}_{model._meta.model_name}_{page}", args=args)


def untouched_form(response):
    """The data a browser sends when you open an edit page and press save right away."""
    formsets = [inline.formset for inline in response.context["inline_admin_formsets"]]
    data = {}
    for form in (
        response.context["adminform"].form,
        *(formset.management_form for formset in formsets),
        *(form for formset in formsets for form in formset.forms),
    ):
        for field in form:
            value = field.value()
            if isinstance(field.field, forms.MultiValueField):
                parts = field.field.widget.decompress(value)
                data.update({f"{field.html_name}_{i}": part for i, part in enumerate(parts)})
            elif value is True:
                data[field.html_name] = "on"
            elif value is not None and value is not False:
                data[field.html_name] = value
    return data


def all_rows():
    """Every catalogued row, without the update time that any save changes."""
    return {
        model._meta.label: [
            {name: value for name, value in row.items() if name != "updated_at"}
            for row in model.objects.order_by("pk").values()
        ]
        for model in apps.get_models()
        if model._meta.app_label in ("agent", "concept", "work") and not model.__name__.startswith("Historical")
    }


# Prevents: an admin page crashing after a Django or package upgrade, a renamed field still
# listed in search_fields, or a broken record name. Records are needed: an empty list shows no names.
@pytest.mark.parametrize("model", ADMIN_MODELS, ids=lambda model: model._meta.label)
def test_admin_pages_open(staff, library, model):
    record = model.objects.first()
    for url in (
        admin_url(model, "changelist"),
        admin_url(model, "changelist") + "?q=臺灣",
        admin_url(model, "add"),
        admin_url(model, "change", record.pk),
    ):
        assert staff.get(url).status_code == 200, url


# Prevents: opening a record and saving it untouched losing its date, credits, concepts or awards
@pytest.mark.parametrize("model", [Work, Publication, Agent, Concept, Catalogue], ids=lambda model: model._meta.label)
def test_saving_untouched_record_changes_nothing(staff, library, model):
    url = admin_url(model, "change", model.objects.first().pk)
    before = all_rows()

    assert staff.post(url, untouched_form(staff.get(url))).status_code == 302
    assert all_rows() == before


# Prevents: "only the year is known" turning into January 1st, or the month disappearing on the next edit
@pytest.mark.parametrize(
    "year, month, day, saved_date, precision",
    [
        (2020, "", "", date(2020, 1, 1), "year"),
        (2020, 5, "", date(2020, 5, 1), "month"),
        (2020, 5, 17, date(2020, 5, 17), "day"),
    ],
)
def test_partial_date_survives_save_and_reopen(staff, library, year, month, day, saved_date, precision):
    entered = {"ori_date_partial_0": year, "ori_date_partial_1": month, "ori_date_partial_2": day}
    url = admin_url(Work, "change", library.novel.pk)

    assert staff.post(url, untouched_form(staff.get(url)) | entered).status_code == 302
    library.novel.refresh_from_db()
    assert (library.novel.ori_date, library.novel.ori_date_precision) == (saved_date, precision)
    assert untouched_form(staff.get(url)).items() >= entered.items()


# Prevents: a month or day entered without its year being dropped with no message
@pytest.mark.parametrize("month, day", [(5, ""), ("", 17)])
def test_date_without_year_is_rejected(staff, library, month, day):
    entered = {"ori_date_partial_0": "", "ori_date_partial_1": month, "ori_date_partial_2": day}
    url = admin_url(Work, "change", library.novel.pk)

    response = staff.post(url, untouched_form(staff.get(url)) | entered)
    assert response.status_code == 200 and "ori_date_partial" in response.context["adminform"].form.errors


def relate_novel_to_story(staff, library):
    """Add a 關聯 on the edit page of the newer work. Saving puts the older work first."""
    url = admin_url(Work, "change", library.novel.pk)
    new_row = {
        "rels_as_subject-TOTAL_FORMS": 1,
        "rels_as_subject-0-object_work": library.story.pk,
        "rels_as_subject-0-kind": RelationKind.RELATED,
    }
    return staff.post(url, untouched_form(staff.get(url)) | new_row)


# Prevents: a 500 when two works are already related and the same relation is added from the other work
def test_adding_existing_relation_from_other_side_shows_error(staff, library):
    response = relate_novel_to_story(staff, library)
    assert response.status_code == 200 and response.context["errors"]


# Prevents: the check above also blocking a new relation, or a work being linked to itself
def test_adding_new_relation_from_newer_work(staff, library):
    WorkRelation.objects.all().delete()

    assert relate_novel_to_story(staff, library).status_code == 302
    relation = WorkRelation.objects.get()
    assert (relation.subject_work, relation.object_work) == (library.story, library.novel)

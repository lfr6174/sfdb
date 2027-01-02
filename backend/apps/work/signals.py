"""Keep Work.updated_at in step with the data shown on the work's page."""

from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from django.utils import timezone

from .models import Manifestation, Work, WorkAgent, WorkCatalogue, WorkConcept, WorkRelation


@receiver([post_save, post_delete], sender=WorkAgent)
@receiver([post_save, post_delete], sender=WorkConcept)
@receiver([post_save, post_delete], sender=Manifestation)
@receiver([post_save, post_delete], sender=WorkCatalogue)
def touch_work(instance, **kwargs):
    Work.objects.filter(pk=instance.work_id).update(updated_at=timezone.now())


@receiver([post_save, post_delete], sender=WorkRelation)
def touch_related_works(instance, **kwargs):
    Work.objects.filter(pk__in=[instance.subject_work_id, instance.object_work_id]).update(updated_at=timezone.now())

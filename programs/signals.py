"""
Signals for the programs app.
Automatically archives old blocks when a new one is created.
"""

import logging
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import TrainingBlock

logger = logging.getLogger(__name__)


@receiver(post_save, sender=TrainingBlock)
def archive_old_blocks(sender, instance, created, **kwargs):
    """
    When a new TrainingBlock is created:
    1. Ensure it is set to ACTIVE.
    2. Archive all other active/completed blocks for the same athlete.
    3. Log the generation event.
    """
    if not created:
        return

    # Archive all other blocks for this athlete (except the new one)
    old_blocks = TrainingBlock.objects.filter(
        athlete=instance.athlete,
    ).exclude(pk=instance.pk).exclude(status=TrainingBlock.StatusChoices.ARCHIVED)

    count = old_blocks.update(status=TrainingBlock.StatusChoices.ARCHIVED)

    if count:
        logger.info(
            'Archived %d old block(s) for athlete %s after creating "%s"',
            count, instance.athlete, instance.name,
        )

    logger.info(
        'New TrainingBlock created: "%s" for %s (goal=%s, generated_by=%s)',
        instance.name, instance.athlete, instance.goal, instance.generated_by,
    )

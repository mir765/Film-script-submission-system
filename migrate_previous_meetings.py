# Sync old ScriptAction meeting requests to Meeting model
import django
import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from pages.models import ScriptAction, Meeting

actions = ScriptAction.objects.filter(action_type__in=['meeting_request', 'meeting_confirmed', 'meeting_rejected'], meeting__isnull=True)
count = 0
for action in actions:
    if action.meeting_date:
        m_date = action.meeting_date.date()
        m_time = action.meeting_date.time()
    else:
        from django.utils import timezone
        now = timezone.now()
        m_date = now.date()
        m_time = now.time()

    status = 'pending'
    if action.status == 'confirmed' or action.action_type == 'meeting_confirmed':
        status = 'accepted'
    elif action.status == 'rejected' or action.action_type == 'meeting_rejected':
        status = 'rejected'

    actor = action.actor_or_producer
    creator = action.script.uploader

    meeting = Meeting.objects.create(
        script=action.script,
        actor=actor,
        creator=creator,
        meeting_date=m_date,
        meeting_time=m_time,
        status=status
    )
    # Update created_at to match the action's creation timestamp
    Meeting.objects.filter(id=meeting.id).update(created_at=action.created_at)

    action.meeting = meeting
    action.save()
    count += 1

print(f"Successfully migrated {count} previous meeting actions.")

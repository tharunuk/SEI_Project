from crm.models import SEISystemSettings, Enquiry, CRMTask, InAppNotification
from django.utils import timezone

def sei_settings(request):
    """Makes central operational controls and live sidebar badges accessible in all templates."""
    try:
        settings_obj = SEISystemSettings.get_settings()
    except Exception:
        settings_obj = None

    new_enquiries = 0
    overdue_tasks = 0
    unread_notifs = 0

    if request.user.is_authenticated and request.user.is_staff:
        try:
            new_enquiries = Enquiry.objects.filter(status='NEW').count()
            overdue_tasks = CRMTask.objects.filter(status__in=['PENDING', 'IN_PROGRESS'], due_date__lt=timezone.now().date()).count()
            unread_notifs = InAppNotification.objects.filter(user=request.user, is_read=False).count()
        except Exception:
            pass

    return {
        'sei_settings': settings_obj,
        'new_enquiries_count': new_enquiries,
        'overdue_tasks_count': overdue_tasks,
        'unread_notifs_count': unread_notifs,
    }

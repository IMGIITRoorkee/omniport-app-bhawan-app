from datetime import datetime, time

from django.core.exceptions import ValidationError
from django.utils import timezone


def sanitize_leaving_date(value, joined=None):
    """
    Turn the leaving date sent when deregistering into the datetime to store
    as Resident.end_date
    :param value: the date as 'YYYY-MM-DD', or None/'' when none was sent
    :param joined: the resident's start_date, if known
    :return: now, if no date or today's date was sent; otherwise the start of
    that day in local time
    :raise ValidationError: if the date is malformed, in the future, or before
    the joining date
    """

    if not value:
        return datetime.now()

    try:
        leaving = datetime.strptime(value, '%Y-%m-%d').date()
    except (TypeError, ValueError):
        raise ValidationError('Leaving date must be in YYYY-MM-DD format')

    today = timezone.localdate()
    if leaving > today:
        raise ValidationError('Leaving date cannot be in the future')

    if joined is not None:
        if timezone.is_aware(joined):
            joined = timezone.localtime(joined)
        if leaving < joined.date():
            raise ValidationError(
                f'Leaving date cannot be before the joining date ({joined.date():%d/%m/%Y})'
            )

    if leaving == today:
        return datetime.now()
    return timezone.make_aware(datetime.combine(leaving, time.min))

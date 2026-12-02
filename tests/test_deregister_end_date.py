from datetime import datetime, timedelta

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from bhawan_app.constants import statuses
from bhawan_app.models import Resident
from bhawan_app.tests.factories import (
    client_for,
    create_hostel_admin,
    create_residence,
    create_student,
)
from bhawan_app.utils.dates import sanitize_leaving_date


class DeregisterEndDateTests(APITestCase):
    """
    Deregister takes an optional `end_date` (YYYY-MM-DD): the date the student
    left the Bhawan. Without it, the student is deregistered as of now.
    """

    def setUp(self):
        self.hostel = create_residence('azb')
        self.warden = client_for(create_hostel_admin(self.hostel))
        self.student = create_student()
        self.joined = timezone.make_aware(datetime(2024, 7, 1, 10, 0))
        Resident.objects.create(
            person=self.student,
            hostel=self.hostel,
            room_number='A-101',
            fee_type=statuses.LIVING,
            start_date=self.joined,
        )

    def deregister(self, end_date=None):
        url = f'/api/bhawan_app/{self.hostel.code}/resident/{self.student.id}/deregister/'
        if end_date is not None:
            url += f'?end_date={end_date}'
        return self.warden.get(url)

    def residency(self):
        return Resident.objects.get(person=self.student)

    def test_without_end_date_uses_now(self):
        before = timezone.now()
        response = self.deregister()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        residency = self.residency()
        self.assertFalse(residency.is_resident)
        self.assertGreaterEqual(residency.end_date, before - timedelta(seconds=1))

    def test_past_end_date_is_saved(self):
        response = self.deregister('2025-05-31')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        residency = self.residency()
        self.assertFalse(residency.is_resident)
        self.assertEqual(timezone.localtime(residency.end_date).date().isoformat(), '2025-05-31')

    def test_end_date_today_is_allowed(self):
        today = timezone.localdate()
        response = self.deregister(today.isoformat())

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(timezone.localtime(self.residency().end_date).date(), today)

    def test_end_date_on_joining_day_is_allowed(self):
        response = self.deregister('2024-07-01')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(self.residency().is_resident)

    def test_future_end_date_is_rejected(self):
        tomorrow = timezone.localdate() + timedelta(days=1)
        response = self.deregister(tomorrow.isoformat())

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('future', response.json()['error'])
        self.assertTrue(self.residency().is_resident)

    def test_end_date_before_joining_is_rejected(self):
        response = self.deregister('2024-06-30')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('joining date', response.json()['error'])
        self.assertTrue(self.residency().is_resident)

    def test_malformed_end_date_is_rejected(self):
        response = self.deregister('31-05-2025')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('YYYY-MM-DD', response.json()['error'])
        self.assertTrue(self.residency().is_resident)


class SanitizeLeavingDateTests(SimpleTestCase):
    """
    sanitize_leaving_date() on its own, without the view
    """

    joined = timezone.make_aware(datetime(2024, 7, 1, 10, 0))

    def test_no_date_means_now(self):
        for value in (None, ''):
            before = datetime.now()
            self.assertGreaterEqual(sanitize_leaving_date(value, self.joined), before)

    def test_today_means_now(self):
        before = datetime.now()
        result = sanitize_leaving_date(timezone.localdate().isoformat(), self.joined)
        self.assertGreaterEqual(result, before)

    def test_past_date_is_start_of_that_day_in_local_time(self):
        result = sanitize_leaving_date('2025-05-31', self.joined)
        self.assertTrue(timezone.is_aware(result))
        local = timezone.localtime(result)
        self.assertEqual((local.date().isoformat(), local.hour, local.minute), ('2025-05-31', 0, 0))

    def test_without_joining_date_only_the_future_is_rejected(self):
        self.assertEqual(
            timezone.localtime(sanitize_leaving_date('2000-01-01')).date().isoformat(), '2000-01-01'
        )

    def test_rejects_bad_dates_with_a_message(self):
        tomorrow = (timezone.localdate() + timedelta(days=1)).isoformat()
        cases = {
            '31-05-2025': 'YYYY-MM-DD',
            '2025-02-30': 'YYYY-MM-DD',
            tomorrow: 'future',
            '2024-06-30': 'joining date (01/07/2024)',
        }
        for value, message in cases.items():
            with self.subTest(value=value):
                with self.assertRaises(ValidationError) as caught:
                    sanitize_leaving_date(value, self.joined)
                self.assertIn(message, caught.exception.messages[0])

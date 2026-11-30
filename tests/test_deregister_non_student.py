import swapper
from django.core.exceptions import ValidationError
from rest_framework import status
from rest_framework.test import APITestCase

from bhawan_app.constants import statuses
from bhawan_app.models import Resident
from bhawan_app.tests.factories import (
    client_for,
    create_hostel_admin,
    create_person,
    create_residence,
    create_student,
)

Student = swapper.load_model('kernel', 'Student')


class DeregisterNonStudentResidentTests(APITestCase):
    """
    A resident whose Student record is removed after registration (an alumni or
    graduation purge, a re-import) becomes a resident with no Student record.
    Such a resident must still be deregisterable; previously resident.save()
    re-ran the student-only validation in clean() and returned 500.
    """

    def setUp(self):
        self.hostel = create_residence('azb')
        self.warden = client_for(create_hostel_admin(self.hostel))
        self.person = create_student()
        Resident.objects.create(
            person=self.person,
            hostel=self.hostel,
            room_number='A-101',
            fee_type=statuses.LIVING,
        )
        # The Student record is removed after the resident was registered.
        Student.objects.filter(person=self.person).delete()

    def test_deregister_non_student_resident_succeeds(self):
        response = self.warden.get(
            f'/api/bhawan_app/{self.hostel.code}/resident/{self.person.id}/deregister/'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        residency = Resident.objects.get(person=self.person)
        self.assertFalse(residency.is_resident)
        self.assertIsNotNone(residency.end_date)

    def test_registering_a_non_student_is_still_blocked(self):
        non_student = create_person('Non Student')

        with self.assertRaises(ValidationError):
            Resident.objects.create(
                person=non_student,
                hostel=self.hostel,
                room_number='B-202',
                fee_type=statuses.LIVING,
            )

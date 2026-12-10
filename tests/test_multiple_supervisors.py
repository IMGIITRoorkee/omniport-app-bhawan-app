from django.core.exceptions import ValidationError
from rest_framework.test import APITestCase

from bhawan_app.constants import designations
from bhawan_app.models.roles import HostelAdmin
from bhawan_app.tests.factories import (
    create_hostel_admin,
    create_person,
    create_residence,
)


class MultipleSupervisorsTests(APITestCase):
    """
    A Bhawan can have several Supervisors; every other office stays
    single-holder, and a person still holds one office per Bhawan.
    """

    def setUp(self):
        self.hostel = create_residence('vik')

    def test_two_supervisors_allowed(self):
        create_hostel_admin(self.hostel, designations.SUPERVISOR)
        create_hostel_admin(self.hostel, designations.SUPERVISOR)
        self.assertEqual(
            HostelAdmin.objects.filter(
                hostel=self.hostel, designation=designations.SUPERVISOR
            ).count(),
            2,
        )

    def test_second_warden_rejected(self):
        create_hostel_admin(self.hostel, designations.WARDEN)
        with self.assertRaises(ValidationError):
            create_hostel_admin(self.hostel, designations.WARDEN)

    def test_one_office_per_person_per_hostel(self):
        person = create_person()
        HostelAdmin.objects.create(
            person=person, hostel=self.hostel, designation=designations.SUPERVISOR
        )
        with self.assertRaises(ValidationError):
            HostelAdmin.objects.create(
                person=person, hostel=self.hostel, designation=designations.WARDEN
            )

    def test_supervisor_of_many_hostels(self):
        person = create_person()
        for code in ('ank', 'khs'):
            HostelAdmin.objects.create(
                person=person,
                hostel=create_residence(code),
                designation=designations.SUPERVISOR,
            )
        HostelAdmin.objects.create(
            person=person, hostel=self.hostel, designation=designations.SUPERVISOR
        )
        self.assertEqual(HostelAdmin.objects.filter(person=person).count(), 3)

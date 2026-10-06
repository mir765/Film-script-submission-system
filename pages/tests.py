from django.test import TestCase
from django.urls import reverse

from .models import (
    AnalysisLog,
    CaseStudy,
    CertificationCategory,
    ContentReport,
    Guideline,
    TimelineStep,
    User,
)


class BasePagesTestCase(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username='admin',
            email='admin@test.com',
            password='pass12345',
            role='admin',
        )
        self.user = User.objects.create_user(
            username='user1',
            email='user@test.com',
            password='pass12345',
            role='user',
        )
        self.guideline = Guideline.objects.create(
            title='Violence Rule',
            description='No graphic violence.',
            category='Violence',
            certification='A',
        )
        self.case = CaseStudy.objects.create(
            title='Reference Case',
            incident='Violence-heavy scenes were reviewed.',
            decision='Adults-only classification applied.',
            lesson='Strong violence pushes the rating upward.',
            certification='A',
        )
        TimelineStep.objects.create(
            title='Submit Application',
            description='Initial submission step.',
            authority='Producer',
            time_required='1 day',
        )


class RoutingTests(BasePagesTestCase):
    def test_timeline_route_is_available(self):
        response = self.client.get(reverse('timeline'))
        self.assertEqual(response.status_code, 200)

    def test_casestudies_route_has_name_and_renders(self):
        response = self.client.get(reverse('casestudies'))
        self.assertEqual(response.status_code, 200)

    def test_public_resolved_reports_is_public(self):
        response = self.client.get(reverse('public_resolved_reports'))
        self.assertEqual(response.status_code, 200)


class AccessControlTests(BasePagesTestCase):
    def test_non_admin_cannot_access_admin_content_management(self):
        self.client.login(username='user@test.com', password='pass12345')
        response = self.client.get(reverse('manage_categories'))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('admin_login'), response.url)

    def test_admin_can_access_admin_content_management(self):
        self.client.login(username='admin@test.com', password='pass12345')
        response = self.client.get(reverse('manage_categories'))
        self.assertEqual(response.status_code, 200)

    def test_violation_report_form_is_public(self):
        response = self.client.get(reverse('submit_report'))
        self.assertEqual(response.status_code, 200)


class ComplianceFlowTests(BasePagesTestCase):
    def test_compliance_endpoint_requires_csrf_token(self):
        csrf_client = self.client_class(enforce_csrf_checks=True)
        csrf_client.force_login(self.user)
        response = csrf_client.post(
            reverse('generate_compliance_checklist'),
            {'violence': 'high', 'language': 'strong', 'substance': 'explicit'},
        )
        self.assertEqual(response.status_code, 403)

    def test_compliance_endpoint_creates_result_and_analytics(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse('generate_compliance_checklist'),
            {'violence': 'high', 'language': 'strong', 'substance': 'explicit'},
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload['suggested_category'], 'A')
        self.assertEqual(AnalysisLog.objects.count(), 1)
        self.assertEqual(AnalysisLog.objects.first().violence_level, 'high')

    def test_admin_analytics_uses_current_selfcheck_value_set(self):
        AnalysisLog.objects.create(
            violence_level='high',
            language_level='strong',
            substance_level='explicit',
            predicted_rating='A',
        )
        self.client.force_login(self.admin)
        response = self.client.get(reverse('admin_analytics'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['most_common_factor'], 'Violence')


class SearchTests(BasePagesTestCase):
    def test_search_redirects_to_named_case_studies_route(self):
        response = self.client.get(reverse('search'), {'q': 'Reference'})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('casestudies'))


class ReportWorkflowTests(BasePagesTestCase):
    def test_admin_can_open_report_pages(self):
        report = ContentReport.objects.create(
            movie_name='Test Film',
            guideline=self.guideline,
            violation_description='Contains scenes under review.',
        )
        self.client.force_login(self.admin)
        manage_response = self.client.get(reverse('manage_reports'))
        review_response = self.client.get(reverse('review_report', args=[report.id]))
        self.assertEqual(manage_response.status_code, 200)
        self.assertEqual(review_response.status_code, 200)


class MeetingTests(BasePagesTestCase):
    def setUp(self):
        super().setUp()
        self.actor = User.objects.create_user(
            username='actor1',
            email='actor@test.com',
            password='pass12345',
            role='actor',
        )
        self.producer = User.objects.create_user(
            username='producer1',
            email='producer@test.com',
            password='pass12345',
            role='producer',
        )
        from .models import Script
        self.script = Script.objects.create(
            title='Test Screenplay',
            genre='Drama',
            description='A gripping story.',
            uploader=self.user,
            target_user=self.actor,
        )

    def test_actor_can_request_meeting(self):
        self.client.force_login(self.actor)
        response = self.client.post(
            reverse('request_meeting', args=[self.script.id]),
            {'meeting_date': '2026-06-20T10:00', 'message': 'Narration request'},
        )
        self.assertEqual(response.status_code, 302)
        
        from .models import Meeting, ScriptAction
        self.assertEqual(Meeting.objects.count(), 1)
        meeting = Meeting.objects.first()
        self.assertEqual(meeting.status, 'pending')
        self.assertEqual(str(meeting.meeting_date), '2026-06-20')
        self.assertEqual(str(meeting.meeting_time), '10:00:00')
        
        self.assertEqual(ScriptAction.objects.count(), 1)
        action = ScriptAction.objects.first()
        self.assertEqual(action.meeting, meeting)

    def test_creator_can_accept_meeting(self):
        # Create a pending meeting
        from .models import Meeting, ScriptAction
        meeting = Meeting.objects.create(
            script=self.script,
            actor=self.actor,
            creator=self.user,
            meeting_date='2026-06-20',
            meeting_time='10:00',
            status='pending',
        )
        action = ScriptAction.objects.create(
            script=self.script,
            actor_or_producer=self.actor,
            meeting=meeting,
            action_type='meeting_request',
            status='pending',
        )

        self.client.force_login(self.user)
        response = self.client.post(reverse('accept_meeting', args=[meeting.id]))
        self.assertEqual(response.status_code, 302)

        meeting.refresh_from_db()
        self.assertEqual(meeting.status, 'accepted')

        action.refresh_from_db()
        self.assertEqual(action.status, 'confirmed')
        self.assertEqual(action.action_type, 'meeting_confirmed')

        self.script.refresh_from_db()
        self.assertEqual(self.script.status, 'meeting scheduled')

    def test_actor_cannot_cancel_accepted_meeting(self):
        from .models import Meeting
        meeting = Meeting.objects.create(
            script=self.script,
            actor=self.actor,
            creator=self.user,
            meeting_date='2026-06-20',
            meeting_time='10:00',
            status='accepted',
        )
        self.client.force_login(self.actor)
        response = self.client.post(reverse('cancel_meeting', args=[meeting.id]))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Meeting.objects.count(), 1)

    def test_role_based_access_to_meetings(self):
        from .models import Meeting
        meeting = Meeting.objects.create(
            script=self.script,
            actor=self.actor,
            creator=self.user,
            meeting_date='2026-06-20',
            meeting_time='10:00',
            status='pending',
        )
        # Actor can see
        self.client.force_login(self.actor)
        response = self.client.get(reverse('my_meetings'))
        self.assertEqual(response.status_code, 200)

        # Creator can see
        self.client.force_login(self.user)
        response = self.client.get(reverse('my_meetings'))
        self.assertEqual(response.status_code, 200)

        # Admin can see
        self.client.force_login(self.admin)
        response = self.client.get(reverse('my_meetings'))
        self.assertEqual(response.status_code, 200)

        # Producer is blocked
        self.client.force_login(self.producer)
        response = self.client.get(reverse('my_meetings'))
        self.assertEqual(response.status_code, 403)


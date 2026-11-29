from django.test import TestCase, Client as TestClient
from django.urls import reverse
from decimal import Decimal
from django.contrib.auth.models import User
from crm.models import Client, Opportunity, Gate1Handover, Gate2Clearance, Gate3PostMortem, SEISystemSettings
from crm.services.ai_engine import SEIAIEngine

class SEICRMTests(TestCase):
    def setUp(self):
        # Staff user
        self.staff_user = User.objects.create_user(
            username='tony_test', password='password123', is_staff=True, first_name='Tony'
        )
        # Client user
        self.client_user = User.objects.create_user(
            username='client_test', password='password123', is_staff=False, first_name='Leslie'
        )

        self.client_obj = Client.objects.create(
            user=self.client_user,
            name="Pure Seoul UK Ltd",
            brand_name="PURESEOUL",
            client_type="RETAIL",
            headquarters="London, UK",
            locations_count=6
        )
        self.opp = Opportunity.objects.create(
            title="PURESEOUL Oxford Street Test",
            client=self.client_obj,
            project_type="RETAIL",
            square_footage=2400,
            estimated_value=Decimal('285000.00'),
            stage="ESTIMATING_DESIGN"
        )
        self.gate1 = Gate1Handover.objects.create(opportunity=self.opp)
        self.gate2 = Gate2Clearance.objects.create(opportunity=self.opp)
        self.gate3 = Gate3PostMortem.objects.create(opportunity=self.opp)

    def test_login_page_confidentiality(self):
        """Verifies that the login page is private and does not leak credentials or role chips."""
        c = TestClient()
        response = c.get(reverse('crm:login'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Sign In to Your Portal")
        # Ensure credentials, demo chips and auto-fill buttons are NOT present
        self.assertNotContains(response, "admin123")
        self.assertNotContains(response, "tony123")
        self.assertNotContains(response, "client123")
        self.assertNotContains(response, "Quick Demo Auto-Fill")

    def test_customer_signup_flow(self):
        """Verifies that new customer registration sets is_staff=False and grants portal access only."""
        c = TestClient()
        response = c.post(reverse('crm:signup'), {
            'account_type': 'client',
            'first_name': 'Sarah',
            'last_name': 'Baker',
            'email': 'sarah@newclient.co.uk',
            'brand_name': 'Artisan Bakery Co',
            'username': 'sarah_baker',
            'password': 'mypassword123',
            'password_confirm': 'mypassword123',
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('crm:client_portal'))

        new_user = User.objects.get(username='sarah_baker')
        self.assertFalse(new_user.is_staff)
        self.assertFalse(new_user.is_superuser)
        # Verify client organization was linked
        self.assertTrue(Client.objects.filter(brand_name='Artisan Bakery Co', user=new_user).exists())

    def test_admin_signup_flow(self):
        """Verifies that authorized staff can sign up using the confidential key to gain full controls."""
        c = TestClient()
        # Invalid key attempt
        response = c.post(reverse('crm:signup'), {
            'account_type': 'admin',
            'first_name': 'Marcus',
            'last_name': 'Bell',
            'email': 'marcus@seiuk.com',
            'username': 'marcus_pm',
            'password': 'mypassword123',
            'password_confirm': 'mypassword123',
            'admin_passcode': 'WRONG_KEY'
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username='marcus_pm').exists())

        # Valid key attempt
        response = c.post(reverse('crm:signup'), {
            'account_type': 'admin',
            'first_name': 'Marcus',
            'last_name': 'Bell',
            'email': 'marcus@seiuk.com',
            'username': 'marcus_pm',
            'password': 'mypassword123',
            'password_confirm': 'mypassword123',
            'admin_passcode': 'SEI2026'
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('crm:dashboard'))
        admin_user = User.objects.get(username='marcus_pm')
        self.assertTrue(admin_user.is_staff)
        self.assertTrue(admin_user.is_superuser)

    def test_unauthenticated_redirects_to_login(self):
        c = TestClient()
        response = c.get(reverse('crm:dashboard'))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('crm:login'), response.url)

    def test_dashboard_view_as_staff(self):
        c = TestClient()
        c.login(username='tony_test', password='password123')
        response = c.get(reverse('crm:dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Atelier Operations Command")
        self.assertContains(response, "Active Pipeline Value")

    def test_pipeline_board_view_as_staff(self):
        c = TestClient()
        c.login(username='tony_test', password='password123')
        response = c.get(reverse('crm:pipeline_board'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "PURESEOUL Oxford Street Test")

    def test_client_portal_access_for_customer(self):
        c = TestClient()
        c.login(username='client_test', password='password123')
        response = c.get(reverse('crm:client_portal'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "PURESEOUL Project Hub")
        self.assertContains(response, "PURESEOUL Oxford Street Test")
        # Ensure internal contractor margin and admin controls are NOT visible to the customer!
        self.assertNotContains(response, "Avg Contractor Margin")
        self.assertNotContains(response, "Admin Controls")

    def test_client_restricted_from_staff_crm(self):
        """Customers should be barred from staff CRM and safely redirected to their Client Portal."""
        c = TestClient()
        c.login(username='client_test', password='password123')
        response = c.get(reverse('crm:pipeline_board'))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('crm:client_portal'))

    def test_gate1_hardcoded_enforcement(self):
        """Tests that moving past Gate 1 into Contract Won is blocked when conditions are unverified."""
        c = TestClient()
        c.login(username='tony_test', password='password123')
        
        # Gate 1 is incomplete
        self.assertFalse(self.gate1.passed)
        
        response = c.post(
            reverse('crm:api_update_stage', kwargs={'pk': self.opp.pk}),
            {'new_stage': 'CONTRACT_WON'}
        )
        self.assertEqual(response.status_code, 403)
        data = response.json()
        self.assertFalse(data['success'])
        self.assertEqual(data['blocked_by_gate'], 'GATE_1')

        # Now satisfy Gate 1 conditions
        self.gate1.incoming_power_status = 'THREE_PHASE_CONFIRMED'
        self.gate1.design_pack_status = 'DETAILED_PACK_READY'
        self.gate1.water_drainage_status = 'CONFIRMED_ADEQUATE'
        self.gate1.joinery_workshop_capacity_reserved = True
        self.gate1.mep_engineering_scope_signed_off = True
        self.gate1.save()
        self.assertTrue(self.gate1.passed)

        # Transition is now allowed
        response = c.post(
            reverse('crm:api_update_stage', kwargs={'pk': self.opp.pk}),
            {'new_stage': 'CONTRACT_WON'}
        )
        self.assertEqual(response.status_code, 200)
        self.opp.refresh_from_db()
        self.assertEqual(self.opp.stage, 'CONTRACT_WON')

    def test_ai_brand_research_engine(self):
        research = SEIAIEngine.generate_client_research("PURESEOUL", "RETAIL")
        self.assertIn("Korean beauty", research['summary'])
        self.assertIn("Bespoke Joinery", research['tags'])

    def test_ai_estimate_interrogation(self):
        audit = SEIAIEngine.interrogate_estimate("Test_Sheet.xlsx", "RESTAURANT", 2000, 100000)
        self.assertGreaterEqual(audit['risk_score'], 50)
        self.assertTrue(len(audit['risks']) > 0)

    def test_schedule_of_works_generation(self):
        sow = SEIAIEngine.generate_schedule_of_works("KOKORO Wembley", "RESTAURANT", 1850, 8)
        self.assertEqual(len(sow['phases']), 5)
        self.assertIn("1st Fix MEP", sow['phases'][1]['title'])

    def test_admin_page_controls_and_gate_relaxation(self):
        """Verifies that Directors can toggle gate strictness from Admin settings."""
        settings = SEISystemSettings.get_settings()
        self.assertTrue(settings.enable_strict_gate_enforcement)

        # Relax gate enforcement
        settings.enable_strict_gate_enforcement = False
        settings.save()

        c = TestClient()
        c.login(username='tony_test', password='password123')
        response = c.post(
            reverse('crm:api_update_stage', kwargs={'pk': self.opp.pk}),
            {'new_stage': 'CONTRACT_WON'}
        )
        self.assertEqual(response.status_code, 200)
        self.opp.refresh_from_db()
        self.assertEqual(self.opp.stage, 'CONTRACT_WON')


    def test_ai_assistant_api_staff(self):
        """Verifies that the SEI AI Assistant responds to staff queries with operational data."""
        c = TestClient()
        c.login(username='tony_test', password='password123')
        response = c.post(
            reverse('crm:api_ai_assistant'),
            {'query': 'Show low profit margins'}
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertIn("Commercial Margin Intelligence", data['response'])

    def test_ai_assistant_api_client_margin_masked(self):
        """Verifies that the SEI AI Assistant strictly hides margins from client accounts."""
        c = TestClient()
        c.login(username='client_test', password='password123')
        response = c.post(
            reverse('crm:api_ai_assistant'),
            {'query': 'Show low profit margins'}
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertIn("restricted to SEI Operations", data['response'])

    def test_enquiry_creation_and_conversion_flow(self):
        """Verifies enquiry intake and one-click conversion into Client + Opportunity + Gates."""
        from crm.models import Enquiry
        c = TestClient()
        c.login(username='tony_test', password='password123')
        res = c.post(reverse('crm:enquiry_create'), {
            'company_name': 'Atelier Bakery Ltd',
            'contact_person': 'Clara Reed',
            'email': 'clara@atelierbakery.co.uk',
            'phone': '02079460999',
            'project_name': 'Soho Flagship Bakery Fit-Out',
            'project_type': 'CAFE',
            'project_location': '19 Brewer Street, London W1F 0SH',
            'estimated_value': '165000.00',
            'approx_floor_area': '1200',
            'enquiry_source': 'Direct Inbound',
            'priority': 'HIGH',
            'description': 'Full café fit-out with 3-phase oven supply.',
            'assigned_to': 'Tony Williams',
        })
        self.assertEqual(res.status_code, 302)
        enq = Enquiry.objects.get(company_name='Atelier Bakery Ltd')
        conv = c.get(reverse('crm:enquiry_convert', kwargs={'pk': enq.pk}))
        self.assertEqual(conv.status_code, 302)
        enq.refresh_from_db()
        self.assertEqual(enq.status, 'WON')
        self.assertIsNotNone(enq.converted_client)
        self.assertIsNotNone(enq.converted_opportunity)

    def test_all_core_modules_and_global_search(self):
        """Verifies all 14 CRM modules and global omni-search return 200 OK for staff."""
        c = TestClient()
        c.login(username='tony_test', password='password123')
        for url_name in [
            'crm:dashboard', 'crm:enquiry_list', 'crm:client_list', 'crm:contact_list',
            'crm:pipeline_board', 'crm:task_list', 'crm:meeting_list', 'crm:estimate_list',
            'crm:quotation_list', 'crm:schedule_list', 'crm:document_vault',
            'crm:report_analytics', 'crm:notification_list', 'crm:settings_view',
            'crm:assistant_page',
        ]:
            resp = c.get(reverse(url_name))
            self.assertEqual(resp.status_code, 200, f"Expected 200 on {url_name}")
        search_resp = c.get(reverse('crm:api_global_search'), {'q': 'PURESEOUL'})
        self.assertEqual(search_resp.status_code, 200)
        self.assertTrue(len(search_resp.json()['results']) >= 1)

    def test_ai_provider_and_ms_graph_settings(self):
        """Verifies Super Admin can update AI provider and MS Graph App IDs, and invalid OAuth state is rejected."""
        from crm.models import SEISystemSettings
        User.objects.create_superuser(username='super_test', email='super@seiuk.com', password='password123')
        c = TestClient()
        c.login(username='super_test', password='password123')
        c.post(reverse('crm:settings_view'), {
            'settings_section': 'ai_provider',
            'ai_provider': 'AZURE_OPENAI',
            'ai_model_name': 'gpt-4o-mini',
            'azure_openai_endpoint': 'https://sei-uk-south.openai.azure.com',
            'azure_openai_deployment': 'sei-gpt4o-mini',
        })
        s = SEISystemSettings.get_settings()
        self.assertEqual(s.ai_provider, 'AZURE_OPENAI')
        self.assertEqual(s.azure_openai_deployment, 'sei-gpt4o-mini')

        # Invalid OAuth state should redirect cleanly with error
        cb = c.get(reverse('crm:ms_graph_callback'), {'code': 'fake', 'state': 'invalid'})
        self.assertEqual(cb.status_code, 302)
        self.assertFalse(SEISystemSettings.get_settings().ms_graph_connected)

    def test_markdown_rendering_and_client_agent_assignment(self):
        """Verifies AI brief markdown renders cleanly (no raw ## or **) and staff can be appointed to a client."""
        from crm.templatetags.crm_extras import render_markdown
        rendered = render_markdown("### Automated Intelligence Brief: Nadeem\n**Sector Classification:** Retail\n• Item 1")
        self.assertNotIn("###", rendered)
        self.assertNotIn("**", rendered)
        self.assertIn("<h4", rendered)
        self.assertIn("<strong", rendered)

        c = TestClient()
        c.login(username='tony_test', password='password123')
        res = c.post(reverse('crm:client_detail', kwargs={'pk': self.client_obj.pk}), {
            'action': 'assign_agent',
            'assigned_agent_id': self.staff_user.id,
        })
        self.assertEqual(res.status_code, 302)
        self.client_obj.refresh_from_db()
        self.assertEqual(self.client_obj.assigned_agent, self.staff_user)
        self.assertEqual(self.client_obj.account_owner, 'Tony')

    def test_ai_assistant_handles_greetings_enquiries_and_meetings(self):
        """Verifies chatbot handles greetings, new enquiries, meetings, and dynamic client queries."""
        c = TestClient()
        c.login(username='tony_test', password='password123')
        for q, expected in [
            ('hello', 'SEI AI Business Assistant Ready'),
            ('hey how are u', "I'm doing great"),
            ('thanks', 'very welcome'),
            ('Show me all new client enquiries', 'New Client Enquiries'),
            ('check the enquries', 'Client Enquiries'),
            ('What meetings do we have scheduled?', 'Scheduled Meetings'),
            ('Summarize PURESEOUL project status', 'Client Dossier: PURESEOUL'),
        ]:
            resp = c.post(reverse('crm:api_ai_assistant'), {'query': q})
            self.assertEqual(resp.status_code, 200)
            self.assertIn(expected, resp.json()['response'])

    def test_admin_only_employee_creation_and_auth_pages(self):
        """Verifies Admin Portal employee creation, forgot password, profile, and custom 404 page."""
        from django.test import override_settings
        User.objects.create_superuser(username='admin_emp', email='admin@seiuk.com', password='password123')
        c = TestClient()

        # Non-superuser staff cannot create employee credentials
        c.login(username='tony_test', password='password123')
        c.post(reverse('crm:settings_view'), {
            'settings_section': 'create_employee',
            'first_name': 'Blocked',
            'email': 'blocked@seiuk.com',
            'username': 'blocked_user',
        })
        self.assertFalse(User.objects.filter(username='blocked_user').exists())

        # Superuser creates employee credentials
        c.login(username='admin_emp', password='password123')
        res = c.post(reverse('crm:settings_view'), {
            'settings_section': 'create_employee',
            'first_name': 'Elena',
            'last_name': 'Vance',
            'email': 'elena@seiuk.com',
            'username': 'elena_design',
            'employee_role': 'STAFF',
        })
        self.assertEqual(res.status_code, 302)
        emp = User.objects.get(username='elena_design')
        self.assertTrue(emp.is_staff)
        self.assertFalse(emp.is_superuser)

        # Forgot password & Profile pages render 200
        self.assertEqual(c.get(reverse('crm:password_reset')).status_code, 200)
        self.assertEqual(c.get(reverse('crm:profile')).status_code, 200)

        # Custom 404 page renders cleanly in both DEBUG=True and DEBUG=False
        r404_dev = c.get('/ABC')
        self.assertEqual(r404_dev.status_code, 404)
        self.assertContains(r404_dev, 'Error 404', status_code=404)

        with override_settings(DEBUG=False):
            r404 = c.get('/nonexistent-sei-route/')
            self.assertEqual(r404.status_code, 404)
            self.assertContains(r404, 'Error 404', status_code=404)

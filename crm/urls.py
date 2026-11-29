from django.urls import path, reverse_lazy
from django.contrib.auth import views as auth_views
from crm import views

app_name = 'crm'

urlpatterns = [
    # Auth & Portals
    path('login/', views.login_view, name='login'),
    path('signup/', views.signup_view, name='signup'),
    path('logout/', views.logout_view, name='logout'),
    path('profile/', views.profile_view, name='profile'),
    path('forgot-password/', auth_views.PasswordResetView.as_view(
        template_name='crm/auth/password_reset_form.html',
        email_template_name='crm/auth/password_reset_email.html',
        success_url=reverse_lazy('crm:password_reset_done'),
    ), name='password_reset'),
    path('forgot-password/done/', auth_views.PasswordResetDoneView.as_view(
        template_name='crm/auth/password_reset_done.html',
    ), name='password_reset_done'),
    path('reset/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(
        template_name='crm/auth/password_reset_confirm.html',
        success_url=reverse_lazy('crm:password_reset_complete'),
    ), name='password_reset_confirm'),
    path('reset/done/', auth_views.PasswordResetCompleteView.as_view(
        template_name='crm/auth/password_reset_complete.html',
    ), name='password_reset_complete'),
    path('portal/', views.client_portal, name='client_portal'),

    # Module 1: Dashboard
    path('', views.dashboard, name='dashboard'),

    # Module 2: Enquiries (Leads)
    path('enquiries/', views.enquiry_list, name='enquiry_list'),
    path('enquiries/new/', views.enquiry_create, name='enquiry_create'),
    path('enquiries/<int:pk>/', views.enquiry_detail, name='enquiry_detail'),
    path('enquiries/<int:pk>/convert/', views.enquiry_convert, name='enquiry_convert'),

    # Module 3 & 4: Clients & Contacts
    path('clients/', views.client_list, name='client_list'),
    path('clients/<int:pk>/', views.client_detail, name='client_detail'),
    path('contacts/', views.contact_list, name='contact_list'),

    # Module 5: Opportunities (Kanban Pipeline)
    path('pipeline/', views.pipeline_board, name='pipeline_board'),
    path('opportunities/new/', views.opportunity_create, name='opportunity_create'),
    path('opportunities/<int:pk>/', views.opportunity_detail, name='opportunity_detail'),

    # Module 6: Follow-ups & Tasks
    path('tasks/', views.task_list, name='task_list'),
    path('tasks/new/', views.task_create, name='task_create'),
    path('api/tasks/<int:pk>/toggle/', views.api_toggle_task, name='api_toggle_task'),

    # Module 7: Meetings & Survey Notes
    path('meetings/', views.meeting_list, name='meeting_list'),
    path('meetings/new/', views.meeting_create, name='meeting_create'),

    # Module 8 & 9: Estimates & Quotations
    path('estimates/', views.estimate_list, name='estimate_list'),
    path('estimates/new/', views.estimate_create, name='estimate_create'),
    path('estimates/<int:pk>/', views.estimate_detail, name='estimate_detail'),
    path('quotations/', views.quotation_list, name='quotation_list'),
    path('quotations/new/<int:estimate_id>/', views.quotation_create, name='quotation_create'),
    path('quotations/<int:pk>/', views.quotation_detail, name='quotation_detail'),

    # Module 10: Schedules of Works (WBS)
    path('schedules/', views.schedule_list, name='schedule_list'),
    path('schedules/<int:pk>/', views.schedule_detail, name='schedule_detail'),
    path('schedule-of-works/', views.schedule_of_works_tool, name='schedule_of_works'), # Legacy tool compat

    # Module 11: Document Vault
    path('documents/', views.document_vault, name='document_vault'),

    # Module 12: Reports & Analytics
    path('reports/', views.report_analytics, name='report_analytics'),
    path('reports/export/<str:report_type>/', views.export_report_csv, name='export_report_csv'),
    path('export/csv/', views.export_opportunities_csv, name='export_csv'), # Legacy export compat

    # Module 13 & 14: Notifications, Settings & Admin
    path('notifications/', views.notification_list, name='notification_list'),
    path('settings/', views.settings_view, name='settings_view'),

    # Microsoft Graph OAuth 2.0 Integration
    path('integrations/ms-graph/connect/', views.ms_graph_connect, name='ms_graph_connect'),
    path('integrations/ms-graph/callback/', views.ms_graph_callback, name='ms_graph_callback'),
    path('integrations/ms-graph/disconnect/', views.ms_graph_disconnect, name='ms_graph_disconnect'),

    # AI Business Assistant & Global Omni-Search
    path('assistant/', views.assistant_page, name='assistant_page'),
    path('api/assistant/', views.api_ai_assistant, name='api_ai_assistant'),
    path('api/search/', views.api_global_search, name='api_global_search'),

    # Tools & Migration
    path('estimate-interrogator/', views.estimate_interrogator, name='estimate_interrogator'),
    path('migration/', views.salesforce_migration, name='salesforce_migration'),

    # AJAX APIs for Stage & Gate Updates
    path('api/opportunities/<int:pk>/stage/', views.api_update_stage, name='api_update_stage'),
    path('api/opportunities/<int:pk>/gate/<int:gate_num>/', views.api_update_gate, name='api_update_gate'),
    path('api/clients/<int:pk>/ai-research/', views.api_run_ai_research, name='api_run_ai_research'),
    path('api/opportunities/<int:pk>/department-update/', views.api_add_department_update, name='api_add_department_update'),
    path('api/nudges/<int:pk>/toggle/', views.api_toggle_nudge, name='api_toggle_nudge'),
]

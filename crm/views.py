import json
import csv
from decimal import Decimal
from datetime import timedelta
from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse, HttpResponse
from django.views.decorators.http import require_POST
from django.utils import timezone
from django.contrib import messages
from django.db.models import Sum, Count, Avg, Q
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from functools import wraps

from crm.models import (
    Client, Contact, Opportunity, Gate1Handover, Gate2Clearance,
    Gate3PostMortem, EstimateAudit, DepartmentUpdate, SalesNudge, SEISystemSettings,
    Enquiry, CRMTask, Meeting, Estimate, EstimateLineItem, Quotation,
    ScheduleOfWorks, WorkScheduleItem, CRMDocument, InAppNotification, AuditLog
)
from crm.services.ai_engine import SEIAIEngine
from crm.services.data_importer import SEIDataImporter

def staff_required(view_func):
    """Decorator ensuring that only SEI operations staff can access internal CRM pages."""
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('crm:login')
        if not request.user.is_staff:
            messages.info(request, "This section is restricted to SEI Operations staff. Redirected to your Client Portal.")
            return redirect('crm:client_portal')
        return view_func(request, *args, **kwargs)
    return _wrapped_view

def superuser_required(view_func):
    """Restrict administrative controls and account directories to superusers."""
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('crm:login')
        if not request.user.is_superuser:
            messages.error(request, "The Admin Console is available to superusers only.")
            return redirect('crm:dashboard' if request.user.is_staff else 'crm:client_portal')
        return view_func(request, *args, **kwargs)
    return _wrapped_view

def log_audit(user, action, module_name, record_id="", description="", request=None):
    """Utility to record critical business actions in AuditLog."""
    ip = "127.0.0.1"
    if request:
        ip = request.META.get('HTTP_X_FORWARDED_FOR', request.META.get('REMOTE_ADDR', '127.0.0.1'))
        if ',' in ip:
            ip = ip.split(',')[0].strip()
    try:
        AuditLog.objects.create(
            user=user if user and user.is_authenticated else None,
            action=action,
            module_name=module_name,
            record_id=str(record_id),
            description=description,
            ip_address=ip
        )
    except Exception:
        pass


# ==========================================
# AUTHENTICATION & PORTAL VIEWS
# ==========================================

def login_view(request):
    """
    Confidential authentication portal for staff and client partners.
    Authenticates by username or corporate email.
    """
    if request.user.is_authenticated:
        if request.user.is_superuser:
            return redirect('crm:settings_view')
        if request.user.is_staff:
            return redirect('crm:dashboard')
        return redirect('crm:client_portal')

    if request.method == 'POST':
        login_input = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')

        user_obj = None
        if '@' in login_input:
            matched_user = User.objects.filter(email__iexact=login_input).first()
            if matched_user:
                user_obj = authenticate(request, username=matched_user.username, password=password)
        
        if not user_obj:
            user_obj = authenticate(request, username=login_input, password=password)

        if user_obj is not None:
            login(request, user_obj)
            log_audit(user_obj, "LOGIN_SUCCESS", "AUTH", user_obj.id, f"User {user_obj.username} logged in", request)
            if user_obj.is_superuser:
                messages.success(request, f"Welcome, {user_obj.first_name or user_obj.username}. Admin Console active.")
                return redirect('crm:settings_view')
            if user_obj.is_staff:
                messages.success(request, f"Welcome, {user_obj.first_name or user_obj.username}. Operations Command active.")
                return redirect('crm:dashboard')
            else:
                messages.success(request, f"Welcome to your project portal, {user_obj.first_name or user_obj.username}.")
                return redirect('crm:client_portal')
        else:
            messages.error(request, "Invalid username/email or password. Please verify your credentials.")

    return render(request, 'crm/login.html')


def signup_view(request):
    """Client brand registration & confidential employee onboarding."""
    if request.user.is_authenticated:
        if request.user.is_superuser:
            return redirect('crm:settings_view')
        if request.user.is_staff:
            return redirect('crm:dashboard')
        return redirect('crm:client_portal')

    if request.method == 'POST':
        account_type = request.POST.get('account_type', 'client')
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        email = request.POST.get('email', '').strip()
        username = request.POST.get('username', '').strip().lower()
        password = request.POST.get('password', '')
        password_confirm = request.POST.get('password_confirm', '')
        brand_name = request.POST.get('brand_name', '').strip()
        admin_passcode = request.POST.get('admin_passcode', '').strip()

        if not username or not password:
            messages.error(request, "Username and password are required.")
            return render(request, 'crm/signup.html', {'active_tab': account_type})

        if password != password_confirm:
            messages.error(request, "Passwords do not match.")
            return render(request, 'crm/signup.html', {'active_tab': account_type})

        if User.objects.filter(username=username).exists():
            messages.error(request, f"The username '{username}' is already taken.")
            return render(request, 'crm/signup.html', {'active_tab': account_type})

        if email and User.objects.filter(email=email).exists():
            messages.error(request, f"An account with email '{email}' already exists.")
            return render(request, 'crm/signup.html', {'active_tab': account_type})

        if account_type == 'admin':
            CONFIDENTIAL_ADMIN_KEY = "SEI2026"
            if admin_passcode != CONFIDENTIAL_ADMIN_KEY:
                messages.error(request, "Invalid confidential Admin Authorization Key. Access denied.")
                return render(request, 'crm/signup.html', {'active_tab': 'admin'})

            new_user = User.objects.create_user(
                username=username, email=email, password=password,
                first_name=first_name, last_name=last_name,
                is_staff=True, is_superuser=True
            )
            login(request, new_user)
            log_audit(new_user, "STAFF_REGISTRATION", "AUTH", new_user.id, "Staff account created via key", request)
            messages.success(request, f"Admin account registered successfully. Welcome, {new_user.first_name}!")
            return redirect('crm:dashboard')

        else:
            new_user = User.objects.create_user(
                username=username, email=email, password=password,
                first_name=first_name, last_name=last_name,
                is_staff=False, is_superuser=False
            )
            effective_brand = brand_name or f"{first_name}'s Commercial Account"
            phone = request.POST.get('phone', '').strip()
            client_type = request.POST.get('client_type', 'RETAIL').strip()
            site_address = request.POST.get('site_address', '').strip()
            square_footage = request.POST.get('square_footage', '').strip()

            client_obj, created = Client.objects.get_or_create(
                brand_name=effective_brand,
                defaults={
                    'name': f"{effective_brand} Ltd",
                    'client_type': client_type if client_type in dict(Client.CLIENT_TYPES) else 'RETAIL',
                    'headquarters': 'London, UK',
                    'primary_contact_name': f"{first_name} {last_name}".strip(),
                    'primary_email': email,
                    'primary_phone': phone,
                    'user': new_user
                }
            )
            if not created and not client_obj.user:
                client_obj.user = new_user
                if phone and not client_obj.primary_phone:
                    client_obj.primary_phone = phone
                client_obj.save()

            if not client_obj.ai_research_summary:
                research = SEIAIEngine.generate_client_research(client_obj.brand_name, client_obj.client_type)
                client_obj.ai_research_summary = research['summary']
                client_obj.ai_research_tags = research['tags']
                client_obj.ai_research_last_run = research['timestamp']
                client_obj.save()

            if site_address or square_footage:
                sqft_val = int(square_footage) if (square_footage and square_footage.isdigit()) else 1500
                opp = Opportunity.objects.create(
                    title=f"{effective_brand} - Initial Site Inquiry",
                    client=client_obj,
                    project_type=client_type if client_type in dict(Opportunity.PROJECT_TYPES) else 'RETAIL',
                    site_address=site_address or "London, UK",
                    square_footage=sqft_val,
                    estimated_value=Decimal(str(sqft_val * 95)),
                    stage='ENQUIRY',
                    lead_source='DIRECT_INBOUND',
                    lead_owner='Tony Williams',
                    scope_of_works_brief=f"New fit-out onboarding inquiry registered via client portal for {effective_brand}."
                )
                Gate1Handover.objects.create(opportunity=opp)
                Gate2Clearance.objects.create(opportunity=opp)
                Gate3PostMortem.objects.create(opportunity=opp)

            login(request, new_user)
            log_audit(new_user, "CLIENT_ONBOARDING", "CLIENTS", client_obj.id, f"Client {effective_brand} onboarded", request)
            messages.success(request, f"Account created for {effective_brand}. Welcome to your private Fit-Out Portal!")
            return redirect('crm:client_portal')

    return render(request, 'crm/signup.html', {'active_tab': 'client'})


def logout_view(request):
    """Logs out user safely."""
    if request.user.is_authenticated:
        log_audit(request.user, "LOGOUT", "AUTH", request.user.id, "User logged out", request)
    logout(request)
    messages.info(request, "You have been safely signed out.")
    return redirect('crm:login')


@login_required
def client_portal(request):
    """Client-facing project portal viewing only their own fit-out milestones."""
    client_profile = getattr(request.user, 'client_account', None)

    if not client_profile:
        return render(request, 'crm/client_portal.html', {'client': None, 'opportunities': []})

    opportunities = Opportunity.objects.filter(client=client_profile).exclude(stage='CLOSED_LOST').select_related(
        'gate1_handover', 'gate2_clearance', 'gate3_postmortem'
    ).prefetch_related('department_updates')
    return render(request, 'crm/client_portal.html', {
        'client': client_profile,
        'opportunities': opportunities,
        'is_client_view': True,
    })


# ==========================================
# MODULE 1: EXECUTIVE DASHBOARD
# ==========================================

@staff_required
def dashboard(request):
    """Zoho-inspired executive command center with real database metrics."""
    today = timezone.now().date()
    week_end = today + timedelta(days=7)

    # Core figures from DB
    enquiries_count = Enquiry.objects.count()
    new_enquiries_count = Enquiry.objects.filter(status='NEW').count()
    opps = Opportunity.objects.select_related('client').all()
    active_opps_count = opps.exclude(stage__in=['GATE_3_SIGNOFF', 'CLOSED_LOST']).count()
    total_pipeline_val = opps.exclude(stage='CLOSED_LOST').aggregate(Sum('estimated_value'))['estimated_value__sum'] or Decimal('0.00')
    live_site_deliveries = opps.filter(stage='PROJECT_DELIVERY').count()
    avg_margin = opps.aggregate(Avg('target_margin_percent'))['target_margin_percent__avg'] or 18.5

    tasks_due_today = CRMTask.objects.filter(due_date=today, status__in=['PENDING', 'IN_PROGRESS']).count()
    tasks_overdue = CRMTask.objects.filter(due_date__lt=today, status__in=['PENDING', 'IN_PROGRESS']).count()
    meetings_this_week = Meeting.objects.filter(meeting_date__gte=today, meeting_date__lte=week_end).count()

    estimates_in_prep = Estimate.objects.filter(status__in=['DRAFT', 'IN_REVIEW']).count()
    quotations_sent = Quotation.objects.filter(status='ISSUED').count()
    contracts_won = opps.filter(stage__in=['CONTRACT_WON', 'PROJECT_DELIVERY', 'GATE_3_SIGNOFF']).count()
    contracts_lost = opps.filter(stage='CLOSED_LOST').count()

    # Stage funnel
    stage_counts = []
    for code, label in Opportunity.STAGES:
        c = opps.filter(stage=code).count()
        v = opps.filter(stage=code).aggregate(Sum('estimated_value'))['estimated_value__sum'] or Decimal('0.00')
        stage_counts.append({'code': code, 'label': label, 'count': c, 'value': v})

    # Recent items
    recent_enquiries = Enquiry.objects.order_by('-created_at')[:5]
    recent_tasks = CRMTask.objects.filter(status__in=['PENDING', 'IN_PROGRESS']).order_by('due_date')[:5]
    upcoming_meetings = Meeting.objects.filter(meeting_date__gte=today).order_by('meeting_date', 'start_time')[:5]
    recent_updates = DepartmentUpdate.objects.select_related('opportunity__client').order_by('-created_at')[:6]

    context = {
        'total_enquiries': enquiries_count,
        'new_enquiries': new_enquiries_count,
        'active_projects_count': active_opps_count,
        'total_pipeline_value': total_pipeline_val,
        'live_site_deliveries': live_site_deliveries,
        'avg_margin': round(avg_margin, 1),
        'tasks_due_today': tasks_due_today,
        'tasks_overdue': tasks_overdue,
        'meetings_this_week': meetings_this_week,
        'estimates_in_prep': estimates_in_prep,
        'quotations_sent': quotations_sent,
        'contracts_won': contracts_won,
        'contracts_lost': contracts_lost,
        'stage_counts': stage_counts,
        'recent_enquiries': recent_enquiries,
        'recent_tasks': recent_tasks,
        'upcoming_meetings': upcoming_meetings,
        'recent_updates': recent_updates,
        'gate1_pending': Gate1Handover.objects.filter(passed=False).count(),
        'gate2_pending': Gate2Clearance.objects.filter(passed=False).count(),
    }
    return render(request, 'crm/dashboard.html', context)


# ==========================================
# MODULE 2: ENQUIRIES (LEADS)
# ==========================================

@staff_required
def enquiry_list(request):
    """Enquiry / Lead management list with filters & search."""
    status_filter = request.GET.get('status', '')
    query = request.GET.get('q', '').strip()
    enquiries = Enquiry.objects.all()

    if status_filter:
        enquiries = enquiries.filter(status=status_filter)
    if query:
        enquiries = enquiries.filter(
            Q(company_name__icontains=query) |
            Q(contact_person__icontains=query) |
            Q(project_name__icontains=query) |
            Q(enquiry_number__icontains=query)
        )

    context = {
        'enquiries': enquiries,
        'selected_status': status_filter,
        'query': query,
        'statuses': Enquiry.STATUS_CHOICES,
        'total_count': Enquiry.objects.count(),
        'new_count': Enquiry.objects.filter(status='NEW').count(),
    }
    return render(request, 'crm/enquiries/list.html', context)


@staff_required
def enquiry_create(request):
    """Creates a new enquiry record."""
    if request.method == 'POST':
        enq = Enquiry.objects.create(
            company_name=request.POST.get('company_name'),
            contact_person=request.POST.get('contact_person'),
            email=request.POST.get('email'),
            phone=request.POST.get('phone', ''),
            project_name=request.POST.get('project_name'),
            project_type=request.POST.get('project_type', 'RETAIL'),
            project_location=request.POST.get('project_location', 'London, UK'),
            estimated_value=Decimal(request.POST.get('estimated_value', '100000.00') or '100000.00'),
            approx_floor_area=int(request.POST.get('approx_floor_area', 1500) or 1500),
            enquiry_source=request.POST.get('enquiry_source', 'Direct Inbound'),
            priority=request.POST.get('priority', 'MEDIUM'),
            status='NEW',
            description=request.POST.get('description', ''),
            assigned_to=request.POST.get('assigned_to', 'Tony Williams')
        )
        log_audit(request.user, "CREATE_ENQUIRY", "ENQUIRIES", enq.id, f"Created {enq.enquiry_number}", request)
        messages.success(request, f"Enquiry {enq.enquiry_number} created successfully.")
        return redirect('crm:enquiry_detail', pk=enq.pk)

    return render(request, 'crm/enquiries/form.html', {
        'client_types': Client.CLIENT_TYPES,
        'priorities': Enquiry.PRIORITY_CHOICES,
    })


@staff_required
def enquiry_detail(request, pk):
    """Detailed enquiry dossier with qualification & conversion triggers."""
    enq = get_object_or_404(Enquiry, pk=pk)
    tasks = enq.tasks.all()
    documents = enq.vault_documents.all()
    return render(request, 'crm/enquiries/detail.html', {
        'enquiry': enq,
        'tasks': tasks,
        'documents': documents,
        'statuses': Enquiry.STATUS_CHOICES,
    })


@staff_required
def enquiry_convert(request, pk):
    """Zoho CRM conversion flow: Converts qualified enquiry into Client & Opportunity."""
    enq = get_object_or_404(Enquiry, pk=pk)
    
    # 1. Create or link Client
    client, created = Client.objects.get_or_create(
        brand_name=enq.company_name,
        defaults={
            'name': f"{enq.company_name} Ltd",
            'client_type': enq.project_type,
            'headquarters': enq.project_location,
            'primary_contact_name': enq.contact_person,
            'primary_email': enq.email,
            'primary_phone': enq.phone,
        }
    )

    # 2. Create Primary Contact
    name_parts = enq.contact_person.split(' ', 1)
    first_name = name_parts[0]
    last_name = name_parts[1] if len(name_parts) > 1 else "Contact"
    contact, _ = Contact.objects.get_or_create(
        client=client, email=enq.email,
        defaults={'first_name': first_name, 'last_name': last_name, 'phone': enq.phone, 'is_primary': True}
    )

    # 3. Create Opportunity
    opp = Opportunity.objects.create(
        title=f"{enq.company_name} - {enq.project_name}",
        client=client,
        primary_contact=contact,
        project_type=enq.project_type,
        site_address=enq.project_location,
        square_footage=enq.approx_floor_area,
        estimated_value=enq.estimated_value,
        lead_source='DIRECT_INBOUND',
        lead_owner=enq.assigned_to,
        stage='QUALIFIED',
        scope_of_works_brief=enq.description,
    )
    Gate1Handover.objects.create(opportunity=opp)
    Gate2Clearance.objects.create(opportunity=opp)
    Gate3PostMortem.objects.create(opportunity=opp)

    # 4. Link & mark won
    enq.status = 'WON'
    enq.converted_client = client
    enq.converted_opportunity = opp
    enq.save()

    log_audit(request.user, "CONVERT_ENQUIRY", "ENQUIRIES", enq.id, f"Converted {enq.enquiry_number} to {opp.opp_number}", request)
    messages.success(request, f"Enquiry successfully converted to Opportunity {opp.opp_number} and Client {client.brand_name}!")
    return redirect('crm:opportunity_detail', pk=opp.pk)


# ==========================================
# MODULE 3 & 4: CLIENTS & CONTACTS
# ==========================================

@staff_required
def client_list(request):
    """Client brand directory with sector filtering & metrics."""
    category = request.GET.get('category', '')
    query = request.GET.get('q', '').strip()
    clients = Client.objects.filter(is_archived=False).annotate(
        opp_count=Count('opportunities'),
        total_val=Sum('opportunities__estimated_value')
    )

    if category:
        clients = clients.filter(client_type=category)
    if query:
        clients = clients.filter(Q(brand_name__icontains=query) | Q(name__icontains=query) | Q(client_code__icontains=query))

    return render(request, 'crm/clients/list.html', {
        'clients': clients,
        'categories': Client.CLIENT_TYPES,
        'selected_cat': category,
        'query': query,
    })


@staff_required
def client_detail(request, pk):
    """3-Column Zoho Dossier: Metadata + Tabbed Views + Activity Timeline."""
    client = get_object_or_404(
        Client.objects.select_related('assigned_agent').prefetch_related(
            'contacts', 'opportunities', 'originating_enquiries', 'tasks', 'meetings', 'estimates'
        ),
        pk=pk
    )

    if request.method == 'POST' and request.POST.get('action') == 'assign_agent':
        agent_id = request.POST.get('assigned_agent_id')
        custom_owner = request.POST.get('account_owner', '').strip()
        if agent_id:
            agent_user = User.objects.filter(pk=agent_id, is_staff=True).first()
            if agent_user:
                client.assigned_agent = agent_user
                full_name = f"{agent_user.first_name} {agent_user.last_name}".strip()
                client.account_owner = full_name or agent_user.username
        elif custom_owner:
            client.assigned_agent = None
            client.account_owner = custom_owner
        client.save()
        log_audit(request.user, "ASSIGN_CLIENT_AGENT", "CLIENTS", client.id, f"Appointed {client.account_owner} to {client.brand_name}", request)
        messages.success(request, f"Appointed '{client.account_owner}' as SEI Agent for {client.brand_name}.")
        return redirect('crm:client_detail', pk=client.pk)

    return render(request, 'crm/clients/detail.html', {
        'client': client,
        'contacts': client.contacts.all(),
        'opportunities': client.opportunities.all(),
        'enquiries': client.originating_enquiries.all(),
        'tasks': client.tasks.all(),
        'meetings': client.meetings.all(),
        'estimates': client.estimates.all(),
        'documents': client.vault_documents.all(),
        'staff_users': User.objects.filter(is_staff=True).order_by('first_name', 'username'),
    })


@staff_required
def contact_list(request):
    """Stakeholder contact directory across all accounts."""
    contacts = Contact.objects.select_related('client').all()
    query = request.GET.get('q', '').strip()
    if query:
        contacts = contacts.filter(
            Q(first_name__icontains=query) |
            Q(last_name__icontains=query) |
            Q(email__icontains=query) |
            Q(client__brand_name__icontains=query)
        )
    return render(request, 'crm/contacts/list.html', {'contacts': contacts, 'query': query})


# ==========================================
# MODULE 5: OPPORTUNITIES (KANBAN PIPELINE)
# ==========================================

@staff_required
def pipeline_board(request):
    """Zoho-inspired 10-stage Kanban Pipeline with quality gate shields."""
    type_filter = request.GET.get('project_type', '')
    owner_filter = request.GET.get('lead_owner', '')
    search_query = request.GET.get('q', '').strip()

    opps = Opportunity.objects.select_related('client', 'gate1_handover', 'gate2_clearance', 'gate3_postmortem').all()
    if type_filter:
        opps = opps.filter(project_type=type_filter)
    if owner_filter:
        opps = opps.filter(lead_owner=owner_filter)
    if search_query:
        opps = opps.filter(Q(title__icontains=search_query) | Q(client__brand_name__icontains=search_query) | Q(site_address__icontains=search_query))

    stages_data = []
    for code, label in Opportunity.STAGES:
        stage_opps = [o for o in opps if o.stage == code]
        val = sum((o.estimated_value for o in stage_opps), Decimal('0.00'))
        stages_data.append({
            'code': code,
            'label': label,
            'opportunities': stage_opps,
            'count': len(stage_opps),
            'total_value': val
        })

    owners = Opportunity.objects.values_list('lead_owner', flat=True).distinct()
    return render(request, 'crm/opportunities/pipeline.html', {
        'stages_data': stages_data,
        'project_types': Opportunity.PROJECT_TYPES,
        'owners': owners,
        'selected_type': type_filter,
        'selected_owner': owner_filter,
        'search_query': search_query,
    })


@staff_required
def opportunity_detail(request, pk):
    """Opportunity dossier with Gate 1–3, estimates, SOW & 5-dept context."""
    opp = get_object_or_404(Opportunity.objects.select_related('client', 'primary_contact', 'gate1_handover', 'gate2_clearance', 'gate3_postmortem'), pk=pk)
    gate1, _ = Gate1Handover.objects.get_or_create(opportunity=opp)
    gate2, _ = Gate2Clearance.objects.get_or_create(opportunity=opp)
    gate3, _ = Gate3PostMortem.objects.get_or_create(opportunity=opp)
    sow_data = SEIAIEngine.generate_schedule_of_works(opp.title, opp.get_project_type_display(), opp.square_footage)

    return render(request, 'crm/opportunity_detail.html', {
        'opp': opp,
        'gate1': gate1,
        'gate2': gate2,
        'gate3': gate3,
        'latest_audit': opp.estimate_audits.first(),
        'updates': opp.department_updates.all(),
        'nudges': opp.sales_nudges.all(),
        'estimates': opp.estimates.all(),
        'quotations': opp.quotations.all(),
        'tasks': opp.crm_tasks.all(),
        'meetings': opp.meetings.all(),
        'documents': opp.vault_documents.all(),
        'sow_data': sow_data,
        'stages': Opportunity.STAGES,
    })


@staff_required
def opportunity_create(request):
    """Creates a new fit-out opportunity."""
    if request.method == 'POST':
        client_id = request.POST.get('client_id')
        new_brand = request.POST.get('new_brand_name', '').strip()
        
        if client_id:
            client = get_object_or_404(Client, pk=client_id)
        elif new_brand:
            client_type = request.POST.get('client_type', 'RETAIL')
            client, _ = Client.objects.get_or_create(
                brand_name=new_brand,
                defaults={
                    'name': new_brand + " UK Ltd",
                    'client_type': client_type,
                    'headquarters': "London, UK",
                    'primary_contact_name': request.POST.get('contact_name', 'Client Lead'),
                    'primary_email': request.POST.get('contact_email', '')
                }
            )
            research = SEIAIEngine.generate_client_research(new_brand, client_type)
            client.ai_research_summary = research['summary']
            client.ai_research_tags = research['tags']
            client.save()
        else:
            messages.error(request, "Please select an existing client or enter a brand name.")
            return redirect('crm:opportunity_create')

        sqft = int(request.POST.get('square_footage', 1500) or 1500)
        value = Decimal(request.POST.get('estimated_value', '125000.00') or '125000.00')
        opp = Opportunity.objects.create(
            title=request.POST.get('title'),
            client=client,
            project_type=request.POST.get('project_type', 'RETAIL'),
            site_address=request.POST.get('site_address', 'London, UK'),
            square_footage=sqft,
            estimated_value=value,
            lead_source=request.POST.get('lead_source', 'CLIENT_REFERRAL'),
            lead_owner=request.POST.get('lead_owner', 'Tony Williams'),
            scope_of_works_brief=request.POST.get('scope_of_works_brief', ''),
            stage='NEW_ENQUIRY'
        )
        Gate1Handover.objects.create(opportunity=opp)
        Gate2Clearance.objects.create(opportunity=opp)
        Gate3PostMortem.objects.create(opportunity=opp)

        log_audit(request.user, "CREATE_OPPORTUNITY", "OPPORTUNITIES", opp.id, f"Created {opp.opp_number}", request)
        messages.success(request, f"Opportunity '{opp.title}' registered.")
        return redirect('crm:opportunity_detail', pk=opp.pk)

    return render(request, 'crm/opportunity_form.html', {
        'clients': Client.objects.all().order_by('brand_name'),
        'project_types': Opportunity.PROJECT_TYPES,
        'lead_sources': Opportunity.LEAD_SOURCES,
    })


# ==========================================
# MODULE 6: FOLLOW-UPS & TASKS
# ==========================================

@staff_required
def task_list(request):
    """Task manager with Today, Overdue, Upcoming, and Completed views."""
    today = timezone.now().date()
    view_filter = request.GET.get('view', 'pending')
    tasks = CRMTask.objects.select_related('client', 'opportunity').all()

    if view_filter == 'today':
        tasks = tasks.filter(due_date=today, status__in=['PENDING', 'IN_PROGRESS'])
    elif view_filter == 'overdue':
        tasks = tasks.filter(due_date__lt=today, status__in=['PENDING', 'IN_PROGRESS'])
    elif view_filter == 'completed':
        tasks = tasks.filter(status='COMPLETED')
    else:
        tasks = tasks.filter(status__in=['PENDING', 'IN_PROGRESS'])

    return render(request, 'crm/tasks/list.html', {
        'tasks': tasks,
        'view_filter': view_filter,
        'today_count': CRMTask.objects.filter(due_date=today, status__in=['PENDING', 'IN_PROGRESS']).count(),
        'overdue_count': CRMTask.objects.filter(due_date__lt=today, status__in=['PENDING', 'IN_PROGRESS']).count(),
        'clients': Client.objects.all().order_by('brand_name'),
        'priorities': CRMTask.PRIORITIES,
    })


@staff_required
def task_create(request):
    """Creates a new follow-up task."""
    if request.method == 'POST':
        client_id = request.POST.get('client_id')
        opp_id = request.POST.get('opportunity_id')
        client = Client.objects.filter(id=client_id).first() if client_id else None
        opp = Opportunity.objects.filter(id=opp_id).first() if opp_id else None

        task = CRMTask.objects.create(
            title=request.POST.get('title'),
            description=request.POST.get('description', ''),
            priority=request.POST.get('priority', 'MEDIUM'),
            due_date=request.POST.get('due_date') or timezone.now().date(),
            assigned_to=request.POST.get('assigned_to', 'Tony Williams'),
            client=client,
            opportunity=opp
        )
        log_audit(request.user, "CREATE_TASK", "TASKS", task.id, f"Created task: {task.title}", request)
        messages.success(request, f"Follow-up task '{task.title}' scheduled.")
        return redirect('crm:task_list')
    return redirect('crm:task_list')


@staff_required
@require_POST
def api_toggle_task(request, pk):
    """AJAX toggle task completion."""
    task = get_object_or_404(CRMTask, pk=pk)
    if task.status == 'COMPLETED':
        task.status = 'PENDING'
        task.completed_at = None
    else:
        task.status = 'COMPLETED'
        task.completed_at = timezone.now()
    task.save()
    return JsonResponse({'success': True, 'status': task.status, 'is_completed': task.status == 'COMPLETED'})


# ==========================================
# MODULE 7: MEETINGS & MEETING NOTES
# ==========================================

@staff_required
def meeting_list(request):
    """Meeting directory & calendar schedule."""
    today = timezone.now().date()
    meetings = Meeting.objects.select_related('client', 'contact', 'opportunity').all()
    return render(request, 'crm/meetings/list.html', {
        'meetings': meetings,
        'upcoming_meetings': meetings.filter(meeting_date__gte=today),
        'clients': Client.objects.all().order_by('brand_name'),
    })


@staff_required
def meeting_create(request):
    """Schedules a new site survey or client meeting."""
    if request.method == 'POST':
        client = get_object_or_404(Client, id=request.POST.get('client_id'))
        meeting = Meeting.objects.create(
            title=request.POST.get('title'),
            client=client,
            meeting_date=request.POST.get('meeting_date') or timezone.now().date(),
            start_time=request.POST.get('start_time', '10:00'),
            end_time=request.POST.get('end_time', '11:00'),
            location=request.POST.get('location', 'Site Survey / London'),
            agenda=request.POST.get('agenda', ''),
            meeting_notes=request.POST.get('meeting_notes', ''),
            action_items=request.POST.get('action_items', ''),
            organizer=request.POST.get('organizer', 'Tony Williams')
        )
        log_audit(request.user, "SCHEDULE_MEETING", "MEETINGS", meeting.id, f"Scheduled meeting: {meeting.title}", request)
        messages.success(request, f"Meeting '{meeting.title}' scheduled.")
        return redirect('crm:meeting_list')
    return redirect('crm:meeting_list')


# ==========================================
# MODULE 8 & 9: ESTIMATES & QUOTATIONS
# ==========================================

@staff_required
def estimate_list(request):
    """Fit-Out estimate registers with elemental cost totals."""
    estimates = Estimate.objects.select_related('client', 'opportunity').all()
    return render(request, 'crm/estimates/list.html', {
        'estimates': estimates,
        'opportunities': Opportunity.objects.all(),
    })


@staff_required
def estimate_create(request):
    """Creates a new Bill of Quantities fit-out estimate."""
    if request.method == 'POST':
        opp = get_object_or_404(Opportunity, id=request.POST.get('opportunity_id'))
        est = Estimate.objects.create(
            opportunity=opp,
            client=opp.client,
            title=request.POST.get('title') or f"{opp.client.brand_name} Tender Estimate",
            prepared_by=request.POST.get('prepared_by', 'Tony Williams'),
            demolition_stripout=Decimal(request.POST.get('demolition_stripout', '0') or '0'),
            joinery_bespoke_cost=Decimal(request.POST.get('joinery_bespoke_cost', '0') or '0'),
            mep_engineering_cost=Decimal(request.POST.get('mep_engineering_cost', '0') or '0'),
            finishes_drylining_cost=Decimal(request.POST.get('finishes_drylining_cost', '0') or '0'),
            preliminaries_management_cost=Decimal(request.POST.get('preliminaries_management_cost', '0') or '0'),
            contingency_percent=Decimal(request.POST.get('contingency_percent', '7.5') or '7.5'),
            target_margin_percent=Decimal(request.POST.get('target_margin_percent', '18.5') or '18.5'),
            status='DRAFT'
        )
        log_audit(request.user, "CREATE_ESTIMATE", "ESTIMATES", est.id, f"Created estimate {est.estimate_number}", request)
        messages.success(request, f"Estimate {est.estimate_number} compiled successfully (£{est.quotation_subtotal:,.0f}).")
        return redirect('crm:estimate_detail', pk=est.pk)

    return render(request, 'crm/estimates/form.html', {
        'opportunities': Opportunity.objects.all(),
    })


@staff_required
def estimate_detail(request, pk):
    """Detailed estimate view with margin calculations and quote generator."""
    est = get_object_or_404(Estimate.objects.select_related('opportunity', 'client'), pk=pk)
    return render(request, 'crm/estimates/detail.html', {'estimate': est})


@staff_required
def quotation_list(request):
    """Quotation register tracking issued client tenders."""
    quotes = Quotation.objects.select_related('client', 'opportunity', 'estimate').all()
    return render(request, 'crm/quotations/list.html', {'quotations': quotes})


@staff_required
def quotation_create(request, estimate_id):
    """Generates a formal quotation from an approved estimate."""
    est = get_object_or_404(Estimate, pk=estimate_id)
    quote = Quotation.objects.create(
        opportunity=est.opportunity,
        client=est.client,
        estimate=est,
        net_amount=est.quotation_subtotal,
        vat_amount=est.vat_amount,
        total_amount_inc_vat=est.grand_total_inc_vat,
        status='ISSUED',
        scope_summary=f"Turnkey commercial interior fit-out for {est.client.brand_name} at {est.opportunity.site_address}. Comprising strip-out, direct MEP installations, bespoke joinery from Wembley unit, and architectural finishes.",
        sent_at=timezone.now()
    )
    est.status = 'APPROVED'
    est.save()
    log_audit(request.user, "ISSUE_QUOTATION", "QUOTATIONS", quote.id, f"Issued quote {quote.quote_number}", request)
    messages.success(request, f"Quotation {quote.quote_number} generated and registered.")
    return redirect('crm:quotation_detail', pk=quote.pk)


@staff_required
def quotation_detail(request, pk):
    """Printable/PDF quotation document view."""
    quote = get_object_or_404(Quotation.objects.select_related('opportunity', 'client', 'estimate'), pk=pk)
    return render(request, 'crm/quotations/detail.html', {'quotation': quote})


# ==========================================
# MODULE 10: SCHEDULES OF WORKS (WBS)
# ==========================================

@staff_required
def schedule_list(request):
    """Work Schedule master coordination list."""
    schedules = ScheduleOfWorks.objects.select_related('opportunity', 'client').prefetch_related('items').all()
    return render(request, 'crm/schedules/list.html', {'schedules': schedules})


@staff_required
def schedule_detail(request, pk):
    """Visual 5-phase WBS timeline view."""
    sow = get_object_or_404(ScheduleOfWorks.objects.select_related('opportunity', 'client'), pk=pk)
    return render(request, 'crm/schedules/detail.html', {'sow': sow, 'items': sow.items.all()})


# ==========================================
# MODULE 11: DOCUMENTS VAULT
# ==========================================

@staff_required
def document_vault(request):
    """Categorized document repository (Drawings, Tenders, Specs, Contracts)."""
    category = request.GET.get('category', '')
    documents = CRMDocument.objects.select_related('client', 'opportunity').all()
    if category:
        documents = documents.filter(category=category)

    if request.method == 'POST' and request.FILES.get('document_file'):
        uploaded = request.FILES['document_file']
        client_id = request.POST.get('client_id')
        opp_id = request.POST.get('opportunity_id')
        
        doc = CRMDocument.objects.create(
            title=request.POST.get('title') or uploaded.name,
            category=request.POST.get('category', 'DRAWING_CAD'),
            file=uploaded,
            file_name=uploaded.name,
            file_size_bytes=uploaded.size,
            mime_type=uploaded.content_type,
            client_id=client_id if client_id else None,
            opportunity_id=opp_id if opp_id else None,
            uploaded_by=request.user.first_name or request.user.username
        )
        log_audit(request.user, "UPLOAD_DOCUMENT", "DOCUMENTS", doc.id, f"Uploaded {doc.file_name}", request)
        messages.success(request, f"Document '{doc.file_name}' saved to vault.")
        return redirect('crm:document_vault')

    return render(request, 'crm/documents/vault.html', {
        'documents': documents,
        'categories': CRMDocument.CATEGORIES,
        'selected_cat': category,
        'clients': Client.objects.all().order_by('brand_name'),
        'opportunities': Opportunity.objects.all(),
    })


# ==========================================
# MODULE 12: REPORTS & ANALYTICS
# ==========================================

@staff_required
def report_analytics(request):
    """Business reporting: Enquiries by status/source, Win/Loss, Margins."""
    enquiries_by_status = list(Enquiry.objects.values('status').annotate(count=Count('id')))
    enquiries_by_source = list(Enquiry.objects.values('enquiry_source').annotate(count=Count('id')))
    opps_by_stage = list(Opportunity.objects.values('stage').annotate(count=Count('id'), total=Sum('estimated_value')))
    
    total_won = Opportunity.objects.filter(stage__in=['CONTRACT_WON', 'PROJECT_DELIVERY', 'GATE_3_SIGNOFF']).count()
    total_lost = Opportunity.objects.filter(stage='CLOSED_LOST').count()
    win_rate = round((total_won / max(total_won + total_lost, 1)) * 100, 1)

    return render(request, 'crm/reports/analytics.html', {
        'enquiries_by_status': enquiries_by_status,
        'enquiries_by_source': enquiries_by_source,
        'opps_by_stage': opps_by_stage,
        'total_won': total_won,
        'total_lost': total_lost,
        'win_rate': win_rate,
    })


@staff_required
def export_report_csv(request, report_type):
    """Streams CSV reports of CRM data."""
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="SEI_{report_type}_Report.csv"'
    writer = csv.writer(response)

    if report_type == 'enquiries':
        writer.writerow(['Enquiry Number', 'Company Name', 'Contact', 'Email', 'Phone', 'Project', 'Value', 'Source', 'Status', 'Date'])
        for e in Enquiry.objects.all():
            writer.writerow([e.enquiry_number, e.company_name, e.contact_person, e.email, e.phone, e.project_name, f"{e.estimated_value:.2f}", e.enquiry_source, e.get_status_display(), e.created_at.strftime('%Y-%m-%d')])
    else:
        writer.writerow(['Opp Number', 'Brand Name', 'Title', 'Stage', 'Value', 'Margin %', 'Owner', 'Close Date'])
        for o in Opportunity.objects.select_related('client').all():
            writer.writerow([o.opp_number, o.client.brand_name, o.title, o.get_stage_display(), f"{o.estimated_value:.2f}", f"{o.target_margin_percent:.2f}", o.lead_owner, str(o.expected_close_date or '')])

    return response


# ==========================================
# MODULE 13 & 14: NOTIFICATIONS & SETTINGS
# ==========================================

@staff_required
def notification_list(request):
    """In-app notifications feed."""
    notifs = InAppNotification.objects.filter(user=request.user)
    if request.method == 'POST' and request.POST.get('action') == 'mark_all_read':
        notifs.update(is_read=True)
        messages.success(request, "All notifications marked as read.")
        return redirect('crm:notification_list')
    return render(request, 'crm/notifications/index.html', {'notifications': notifs})


@superuser_required
def settings_view(request):
    """Central system controls, AI provider config, Microsoft Graph OAuth, & audit logs."""
    import secrets
    from crm.services.ai_provider import AIProviderClient
    from crm.services.ms_graph import MicrosoftGraphClient

    settings_obj = SEISystemSettings.get_settings()
    audit_logs = AuditLog.objects.select_related('user').order_by('-created_at')[:50]
    users = User.objects.filter(is_staff=True).prefetch_related('managed_clients').order_by('-is_superuser', 'username')
    clients = Client.objects.select_related('user', 'assigned_agent').annotate(
        opportunity_count=Count('opportunities')
    ).order_by('brand_name', 'name')
    default_redirect = request.build_absolute_uri('/integrations/ms-graph/callback/')

    if request.method == 'POST' and request.user.is_superuser:
        section = request.POST.get('settings_section', 'gates')
        if section == 'ai_provider':
            settings_obj.ai_provider = request.POST.get('ai_provider', settings_obj.ai_provider)
            settings_obj.ai_model_name = request.POST.get('ai_model_name', settings_obj.ai_model_name).strip() or 'gpt-4o-mini'
            settings_obj.azure_openai_endpoint = request.POST.get('azure_openai_endpoint', '').strip()
            settings_obj.azure_openai_deployment = request.POST.get('azure_openai_deployment', '').strip()
            settings_obj.save()
            log_audit(request.user, "UPDATE_AI_CONFIG", "SETTINGS", settings_obj.id, f"Updated AI provider to {settings_obj.ai_provider}", request)
            messages.success(request, f"AI Provider updated to {settings_obj.get_ai_provider_display()}.")
        elif section == 'ms_graph':
            settings_obj.ms_graph_tenant_id = request.POST.get('ms_graph_tenant_id', '').strip()
            settings_obj.ms_graph_client_id = request.POST.get('ms_graph_client_id', '').strip()
            settings_obj.ms_graph_redirect_uri = request.POST.get('ms_graph_redirect_uri', '').strip()
            settings_obj.save()
            log_audit(request.user, "UPDATE_MS_GRAPH", "SETTINGS", settings_obj.id, "Updated Microsoft Graph App Registration IDs", request)
            messages.success(request, "Microsoft Graph configuration saved.")
        elif section == 'create_employee':
            import secrets
            first_name = request.POST.get('first_name', '').strip()
            last_name = request.POST.get('last_name', '').strip()
            email = request.POST.get('email', '').strip().lower()
            username = request.POST.get('username', '').strip() or (email.split('@')[0] if '@' in email else '')
            raw_password = request.POST.get('temp_password', '').strip()
            role_type = request.POST.get('employee_role', 'STAFF')

            if not email or not username:
                messages.error(request, "Work email and username are required to create employee credentials.")
            elif User.objects.filter(username__iexact=username).exists():
                messages.error(request, f"Username '{username}' already exists.")
            elif User.objects.filter(email__iexact=email).exists():
                messages.error(request, f"An account with email '{email}' already exists.")
            else:
                temp_pw = raw_password or f"SEI-{secrets.token_urlsafe(8)}"
                emp = User.objects.create_user(
                    username=username,
                    email=email,
                    password=temp_pw,
                    first_name=first_name or username,
                    last_name=last_name,
                    is_staff=True,
                    is_superuser=(role_type == 'SUPERUSER'),
                )
                log_audit(request.user, "CREATE_STAFF_USER", "SETTINGS", emp.id, f"Admin created employee {emp.username} ({role_type})", request)
                messages.success(
                    request,
                    f"Employee credentials created — Username: {emp.username} | Temp Password: {temp_pw} (share securely with staff member)."
                )
        elif section == 'toggle_user_active':
            target_id = request.POST.get('user_id')
            target_user = User.objects.filter(pk=target_id).first()
            if target_user and target_user.pk != request.user.pk:
                target_user.is_active = not target_user.is_active
                target_user.save()
                state = "activated" if target_user.is_active else "deactivated"
                log_audit(request.user, "TOGGLE_USER_ACTIVE", "SETTINGS", target_user.id, f"User {target_user.username} {state}", request)
                messages.success(request, f"Account '{target_user.username}' {state}.")
        elif section == 'purge_sample_data':
            Quotation.objects.all().delete()
            EstimateLineItem.objects.all().delete()
            Estimate.objects.all().delete()
            WorkScheduleItem.objects.all().delete()
            ScheduleOfWorks.objects.all().delete()
            CRMDocument.objects.all().delete()
            Meeting.objects.all().delete()
            CRMTask.objects.all().delete()
            DepartmentUpdate.objects.all().delete()
            SalesNudge.objects.all().delete()
            EstimateAudit.objects.all().delete()
            Gate1Handover.objects.all().delete()
            Gate2Clearance.objects.all().delete()
            Gate3PostMortem.objects.all().delete()
            Opportunity.objects.all().delete()
            Enquiry.objects.all().delete()
            Contact.objects.all().delete()
            Client.objects.all().delete()
            log_audit(request.user, "PURGE_SAMPLE_DATA", "SETTINGS", settings_obj.id, "Cleared pre-recorded sample CRM data for real-data entry", request)
            messages.success(request, "All pre-recorded sample business records cleared. Database is ready for your real SEI data.")
        else:
            settings_obj.enable_strict_gate_enforcement = request.POST.get('enable_strict_gate_enforcement') == 'on'
            settings_obj.target_min_margin_percent = Decimal(request.POST.get('target_min_margin_percent', '18.00'))
            settings_obj.wembley_joinery_weekly_hours = int(request.POST.get('wembley_joinery_weekly_hours', 240))
            settings_obj.save()
            log_audit(request.user, "UPDATE_SETTINGS", "SETTINGS", settings_obj.id, "Updated central controls", request)
            messages.success(request, "System controls updated.")
        return redirect('crm:settings_view')

    return render(request, 'crm/settings/index.html', {
        'settings': settings_obj,
        'audit_logs': audit_logs,
        'users': users,
        'clients': clients,
        'ai_config': AIProviderClient.resolve_config(),
        'graph_config': MicrosoftGraphClient.get_config(default_redirect_uri=default_redirect),
        'ai_providers': SEISystemSettings.AI_PROVIDER_CHOICES,
        'data_counts': {
            'clients': Client.objects.count(),
            'enquiries': Enquiry.objects.count(),
            'opportunities': Opportunity.objects.count(),
            'estimates': Estimate.objects.count(),
        },
    })


@staff_required
def ms_graph_connect(request):
    """Initiates Microsoft Graph OAuth 2.0 authorization redirect."""
    import secrets
    from crm.services.ms_graph import MicrosoftGraphClient

    if not request.user.is_superuser:
        messages.error(request, "Only Super Admins can connect Microsoft 365 tenant integrations.")
        return redirect('crm:settings_view')

    state = secrets.token_urlsafe(24)
    request.session['ms_graph_oauth_state'] = state
    default_redirect = request.build_absolute_uri('/integrations/ms-graph/callback/')
    auth_url = MicrosoftGraphClient.build_authorize_url(state=state, default_redirect_uri=default_redirect)
    if not auth_url:
        messages.error(request, "Please configure your Azure App Registration Client ID before connecting.")
        return redirect('crm:settings_view')
    return redirect(auth_url)


@staff_required
def ms_graph_callback(request):
    """Handles Microsoft Entra ID OAuth 2.0 callback."""
    from crm.services.ms_graph import MicrosoftGraphClient

    error = request.GET.get('error')
    if error:
        messages.error(request, f"Microsoft 365 authorization declined: {request.GET.get('error_description', error)}")
        return redirect('crm:settings_view')

    state = request.GET.get('state', '')
    expected_state = request.session.get('ms_graph_oauth_state', '')
    if not state or state != expected_state:
        messages.error(request, "Invalid OAuth state parameter. Please try connecting again.")
        return redirect('crm:settings_view')

    code = request.GET.get('code', '')
    default_redirect = request.build_absolute_uri('/integrations/ms-graph/callback/')
    ok, msg = MicrosoftGraphClient.exchange_code_for_token(code, request.session, default_redirect_uri=default_redirect)
    if ok:
        log_audit(request.user, "CONNECT_MS_GRAPH", "SETTINGS", 1, msg, request)
        messages.success(request, msg)
    else:
        messages.error(request, msg)
    return redirect('crm:settings_view')


@staff_required
@require_POST
def ms_graph_disconnect(request):
    """Disconnects Microsoft Graph OAuth session."""
    from crm.services.ms_graph import MicrosoftGraphClient
    if request.user.is_superuser:
        MicrosoftGraphClient.disconnect(request.session)
        log_audit(request.user, "DISCONNECT_MS_GRAPH", "SETTINGS", 1, "Disconnected Microsoft 365", request)
        messages.success(request, "Microsoft 365 Outlook & Calendar disconnected.")
    return redirect('crm:settings_view')


@login_required
def profile_view(request):
    """User profile & password change page for staff and client users."""
    from django.contrib.auth.forms import PasswordChangeForm
    from django.contrib.auth import update_session_auth_hash

    if request.method == 'POST':
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            log_audit(request.user, "CHANGE_PASSWORD", "AUTH", user.id, "User updated their password", request)
            messages.success(request, "Your password has been updated successfully.")
            return redirect('crm:profile')
        messages.error(request, "Please check your current password and ensure the new passwords match.")
    return render(request, 'crm/auth/profile.html')


# ==========================================
# SEI AI ASSISTANT CONSOLE & GLOBAL SEARCH
# ==========================================

@login_required
def assistant_page(request):
    """Dedicated AI Assistant console for staff and client portal users."""
    return render(request, 'crm/assistant/chat.html')


@login_required
@require_POST
def api_ai_assistant(request):
    """AJAX endpoint for the SEI AI Business Assistant."""
    user_query = request.POST.get('query', '').strip()
    if not user_query:
        return JsonResponse({'success': False, 'error': 'Query cannot be empty.'}, status=400)

    history = request.session.get('sei_assistant_history', [])
    response_text = SEIAIEngine.ask_assistant(user_query, user=request.user, history=history)
    history.extend([
        {'role': 'user', 'content': user_query[:2000]},
        {'role': 'assistant', 'content': response_text[:2000]},
    ])
    request.session['sei_assistant_history'] = history[-12:]
    return JsonResponse({
        'success': True,
        'query': user_query,
        'response': response_text,
        'timestamp': timezone.now().strftime('%H:%M')
    })


@staff_required
def api_global_search(request):
    """Global Omni-Search endpoint across all CRM entities."""
    q = request.GET.get('q', '').strip()
    if len(q) < 2:
        return JsonResponse({'results': []})

    results = []
    # 1. Enquiries
    for enq in Enquiry.objects.filter(Q(company_name__icontains=q) | Q(project_name__icontains=q) | Q(enquiry_number__icontains=q))[:4]:
        results.append({
            'title': f"{enq.enquiry_number}: {enq.company_name}",
            'subtitle': f"Enquiry • {enq.project_name} ({enq.get_status_display()})",
            'type': 'Enquiry',
            'url': f"/enquiries/{enq.id}/"
        })

    # 2. Clients
    for cl in Client.objects.filter(Q(brand_name__icontains=q) | Q(name__icontains=q))[:4]:
        results.append({
            'title': cl.brand_name,
            'subtitle': f"Client • {cl.name} ({cl.get_client_type_display()})",
            'type': 'Client',
            'url': f"/clients/{cl.id}/"
        })

    # 3. Opportunities
    for opp in Opportunity.objects.filter(Q(title__icontains=q) | Q(opp_number__icontains=q))[:4]:
        results.append({
            'title': opp.title,
            'subtitle': f"Opportunity • £{opp.estimated_value:,.0f} ({opp.get_stage_display()})",
            'type': 'Opportunity',
            'url': f"/opportunities/{opp.id}/"
        })

    # 4. Estimates
    for est in Estimate.objects.filter(Q(title__icontains=q) | Q(estimate_number__icontains=q))[:3]:
        results.append({
            'title': est.title,
            'subtitle': f"Estimate • {est.estimate_number} (£{est.quotation_subtotal:,.0f})",
            'type': 'Estimate',
            'url': f"/estimates/{est.id}/"
        })

    return JsonResponse({'results': results})


# ==========================================
# AJAX GATE & STAGE APIS (LEGACY TEST COMPATIBLE)
# ==========================================

@require_POST
def api_update_stage(request, pk):
    """AJAX endpoint to update pipeline stage with gate validation."""
    opp = get_object_or_404(Opportunity, pk=pk)
    new_stage = request.POST.get('new_stage')
    
    if new_stage not in dict(Opportunity.STAGES):
        return JsonResponse({'success': False, 'error': 'Invalid pipeline stage.'}, status=400)

    system_settings = SEISystemSettings.get_settings()
    strict_enforcement = system_settings.enable_strict_gate_enforcement

    gate1, _ = Gate1Handover.objects.get_or_create(opportunity=opp)
    if strict_enforcement and new_stage in ['CONTRACT_WON', 'PROJECT_DELIVERY', 'GATE_3_SIGNOFF']:
        gate1.evaluate_gate()
        if not gate1.passed:
            return JsonResponse({
                'success': False,
                'blocked_by_gate': 'GATE_1',
                'error': "Gate 1 Block: Incoming services (3-Phase power/gas/water) and Design Pack must be verified first!"
            }, status=403)

    gate2, _ = Gate2Clearance.objects.get_or_create(opportunity=opp)
    if strict_enforcement and new_stage in ['PROJECT_DELIVERY', 'GATE_3_SIGNOFF']:
        gate2.evaluate_gate()
        if not gate2.passed:
            return JsonResponse({
                'success': False,
                'blocked_by_gate': 'GATE_2',
                'error': "Gate 2 Block: Statutory Landlord License to Alter (LtA) or building control incomplete!"
            }, status=403)

    opp.stage = new_stage
    opp.save()
    log_audit(request.user if request.user.is_authenticated else None, "UPDATE_STAGE", "OPPORTUNITIES", opp.id, f"Stage moved to {new_stage}", request)
    return JsonResponse({'success': True, 'stage': opp.stage, 'stage_label': opp.get_stage_display()})


@require_POST
def api_update_gate(request, pk, gate_num):
    """AJAX update gate fields."""
    opp = get_object_or_404(Opportunity, pk=pk)
    if gate_num == 1:
        gate, _ = Gate1Handover.objects.get_or_create(opportunity=opp)
        gate.incoming_power_status = request.POST.get('incoming_power_status', gate.incoming_power_status)
        gate.gas_meter_status = request.POST.get('gas_meter_status', gate.gas_meter_status)
        gate.water_drainage_status = request.POST.get('water_drainage_status', gate.water_drainage_status)
        gate.design_pack_status = request.POST.get('design_pack_status', gate.design_pack_status)
        gate.joinery_workshop_capacity_reserved = request.POST.get('joinery_workshop_capacity_reserved') == 'true'
        gate.mep_engineering_scope_signed_off = request.POST.get('mep_engineering_scope_signed_off') == 'true'
        gate.save()
        return JsonResponse({'success': True, 'passed': gate.passed})
    elif gate_num == 2:
        gate, _ = Gate2Clearance.objects.get_or_create(opportunity=opp)
        gate.is_listed_property = request.POST.get('is_listed_property') == 'true'
        gate.license_to_alter_status = request.POST.get('license_to_alter_status', gate.license_to_alter_status)
        gate.party_wall_status = request.POST.get('party_wall_status', gate.party_wall_status)
        gate.building_control_lodged = request.POST.get('building_control_lodged') == 'true'
        gate.save()
        return JsonResponse({'success': True, 'passed': gate.passed})
    elif gate_num == 3:
        gate, _ = Gate3PostMortem.objects.get_or_create(opportunity=opp)
        gate.client_practical_completion_signed = request.POST.get('client_practical_completion_signed') == 'true'
        gate.value_engineering_decisions = request.POST.get('value_engineering_decisions', gate.value_engineering_decisions)
        gate.project_learnings = request.POST.get('project_learnings', gate.project_learnings)
        gate.save()
        return JsonResponse({'success': True, 'passed': gate.passed})
    return JsonResponse({'success': False, 'error': 'Invalid gate'}, status=400)


@require_POST
def api_run_ai_research(request, pk):
    """Triggers brand intelligence crawl."""
    client = get_object_or_404(Client, pk=pk)
    res = SEIAIEngine.generate_client_research(client.brand_name, client.client_type, client.website)
    client.ai_research_summary = res['summary']
    client.ai_research_tags = res['tags']
    client.locations_count = res['locations_count']
    client.ai_research_last_run = res['timestamp']
    client.save()
    return JsonResponse({'success': True, 'summary': client.ai_research_summary, 'tags': client.ai_research_tags})


@require_POST
def api_add_department_update(request, pk):
    """Adds 5-department stream note."""
    opp = get_object_or_404(Opportunity, pk=pk)
    up = DepartmentUpdate.objects.create(
        opportunity=opp,
        department=request.POST.get('department'),
        author_name=request.POST.get('author_name', 'Tony Williams'),
        headline=request.POST.get('headline'),
        details=request.POST.get('details'),
        sharepoint_asset_url=request.POST.get('sharepoint_asset_url', '')
    )
    return JsonResponse({'success': True, 'department': up.get_department_display(), 'headline': up.headline})


@require_POST
def api_toggle_nudge(request, pk):
    """Marks sales nudge as actioned."""
    nudge = get_object_or_404(SalesNudge, pk=pk)
    nudge.is_actioned = not nudge.is_actioned
    nudge.actioned_date = timezone.now() if nudge.is_actioned else None
    nudge.save()
    return JsonResponse({'success': True, 'is_actioned': nudge.is_actioned})


# Legacy tools for backward compatibility
@staff_required
def estimate_interrogator(request):
    audits = EstimateAudit.objects.select_related('opportunity__client').order_by('-uploaded_at')[:10]
    return render(request, 'crm/estimate_interrogator.html', {'audits': audits, 'project_types': Opportunity.PROJECT_TYPES})

@staff_required
def schedule_of_works_tool(request):
    return render(request, 'crm/schedule_of_works.html', {'project_types': Opportunity.PROJECT_TYPES})

@staff_required
def salesforce_migration(request):
    return render(request, 'crm/migration.html', {
        'client_count': Client.objects.count(),
        'opp_count': Opportunity.objects.count(),
        'contact_count': Contact.objects.count()
    })

@staff_required
def export_opportunities_csv(request):
    return export_report_csv(request, 'opportunities')

"""
One-time Django shell script to seed Enquiries, Tasks, Meetings, Estimates, Quotations,
Notifications, and ScheduleOfWorks records so every CRM module has live data to display.

Run with:  python manage.py shell < crm/management/commands/seed_activities.py
Or add as management command.
"""
from django.contrib.auth.models import User
from django.utils import timezone
from decimal import Decimal
from datetime import timedelta

from crm.models import (
    Enquiry, Client, Contact, Opportunity, CRMTask, Meeting, Estimate,
    Quotation, ScheduleOfWorks, WorkScheduleItem, InAppNotification,
    CRMDocument, SEISystemSettings
)

today = timezone.now().date()

# --- ENQUIRIES ---
enq_data = [
    {
        'company_name': 'Kerb Food Ltd',
        'contact_person': 'Jago Pearson',
        'email': 'jago@kerbfood.com',
        'phone': '+44 20 7946 0778',
        'project_name': 'Kerb — Seven Dials Market Unit Fit-Out',
        'project_type': 'RESTAURANT',
        'project_location': '35 Earlham St, London WC2H 9LS',
        'estimated_value': Decimal('92000.00'),
        'approx_floor_area': 820,
        'enquiry_source': 'Client Referral (Jose Pizarro)',
        'priority': 'HIGH',
        'status': 'NEW',
        'description': 'Kerb seeking turnkey fit-out for new permanent unit at Seven Dials Market. Client wants bespoke timber counter with integrated ventilation, full MEP, and prep kitchen.',
        'assigned_to': 'Tony Williams',
    },
    {
        'company_name': 'Apartment Group Ltd',
        'contact_person': 'Harriet Marsh',
        'email': 'harriet@apartmentgroup.co.uk',
        'phone': '+44 20 7946 0441',
        'project_name': 'Apartment — Shoreditch Flagship Bar Fit-Out',
        'project_type': 'LEISURE',
        'project_location': '140 Shoreditch High St, London E1 6JE',
        'estimated_value': Decimal('340000.00'),
        'approx_floor_area': 3200,
        'enquiry_source': 'Direct Inbound Website',
        'priority': 'HIGH',
        'status': 'QUALIFIED',
        'description': 'Full commercial fit-out for a 2-floor bar and restaurant concept. Ground floor: bar with feature joinery. First floor: dining room with full kitchen build-out. Listed grade II building — LBC required.',
        'assigned_to': 'Tony Williams',
    },
    {
        'company_name': 'Optika Eyewear UK Ltd',
        'contact_person': 'Søren Madsen',
        'email': 'soren@optikauk.com',
        'phone': '+44 20 7946 0552',
        'project_name': 'Optika — Covent Garden Retail Concept Fit-Out',
        'project_type': 'RETAIL',
        'project_location': '28 King Street, London WC2E 8JH',
        'estimated_value': Decimal('175000.00'),
        'approx_floor_area': 1400,
        'enquiry_source': 'LinkedIn Outreach',
        'priority': 'MEDIUM',
        'status': 'NEW',
        'description': 'Nordic eyewear brand opening first London flagship. Minimalist Scandi aesthetic — white oak shelving systems, concrete floor finish, feature lighting. Needs bespoke dispensing counter.',
        'assigned_to': 'Tony Williams',
    },
]

for d in enq_data:
    Enquiry.objects.get_or_create(
        company_name=d['company_name'],
        project_name=d['project_name'],
        defaults=d
    )

print(f"Seeded {len(enq_data)} enquiries.")

# --- TASKS ---
clients = {c.brand_name: c for c in Client.objects.all()}
opps = {o.opp_number: o for o in Opportunity.objects.all()}

task_data = [
    {
        'title': 'Chase LBC Approval — Apartment Shoreditch',
        'description': 'Follow up with LBHF planning for listed building consent status. Ref: LBHF-2026-0921.',
        'priority': 'HIGH',
        'due_date': today + timedelta(days=1),
        'assigned_to': 'Tony Williams',
        'status': 'PENDING',
    },
    {
        'title': 'Send revised estimate to PURESEOUL Oxford Street',
        'description': 'Rev 3 estimate incorporating client VE request on LED lighting specification.',
        'priority': 'HIGH',
        'due_date': today,
        'assigned_to': 'Tony Williams',
        'status': 'PENDING',
    },
    {
        'title': 'Book site survey — Optika Covent Garden',
        'description': 'Arrange initial measured survey with client contact Søren Madsen. Bring MEP engineer.',
        'priority': 'MEDIUM',
        'due_date': today + timedelta(days=3),
        'assigned_to': 'Tony Williams',
        'status': 'PENDING',
    },
    {
        'title': 'Confirm Wembley joinery slot — KOKORO Wembley',
        'description': 'Workshop schedule shows 2-week gap from Mon 2 Dec. Reserve slot for sushi bar counter fab.',
        'priority': 'HIGH',
        'due_date': today - timedelta(days=1),  # Overdue!
        'assigned_to': 'Elena Vance',
        'status': 'PENDING',
    },
    {
        'title': 'Issue final retention certificate — José Pizarro Bermondsey',
        'description': 'Gate 3 signed off. Issue 5% retention release to finance for processing.',
        'priority': 'MEDIUM',
        'due_date': today + timedelta(days=7),
        'assigned_to': 'Tony Williams',
        'status': 'COMPLETED',
        'completed_at': timezone.now() - timedelta(hours=2),
    },
    {
        'title': 'Prepare CDM F10 notification — Blank Street Covent Garden',
        'description': 'Submit HSE Construction Phase F10 for >30 days project threshold.',
        'priority': 'MEDIUM',
        'due_date': today - timedelta(days=3),  # Overdue!
        'assigned_to': 'Devon Patel',
        'status': 'PENDING',
    },
]

for d in task_data:
    completed_at = d.pop('completed_at', None)
    task, created = CRMTask.objects.get_or_create(title=d['title'], defaults=d)
    if created and completed_at:
        task.completed_at = completed_at
        task.save()

print(f"Seeded {len(task_data)} tasks.")

# --- MEETINGS ---
meeting_data = [
    {
        'title': 'PURESEOUL Oxford St — Rev 3 Design Sign-Off Meeting',
        'meeting_date': today + timedelta(days=2),
        'start_time': '10:00',
        'end_time': '12:00',
        'location': '148 Oxford Street, London W1D 1NB (On-Site)',
        'agenda': 'Review Rev 3 estimate. Agree VE decisions on LED specs and ceiling finish. Confirm contract execution date.',
        'organizer': 'Tony Williams',
        'meeting_notes': '',
        'action_items': '',
    },
    {
        'title': 'KOKORO Wembley — Gate 1 Technical Sign-Off',
        'meeting_date': today + timedelta(days=5),
        'start_time': '14:00',
        'end_time': '15:30',
        'location': '342 High Road, Wembley HA9 6AA (On-Site Survey)',
        'agenda': 'Incoming power verification with Cadent. MEP scope sign-off. Joinery counter dimensions survey.',
        'organizer': 'Tony Williams',
        'meeting_notes': '',
        'action_items': '',
    },
    {
        'title': 'José Pizarro — Project Completion Walk-Around & Gate 3',
        'meeting_date': today - timedelta(days=4),
        'start_time': '11:00',
        'end_time': '12:30',
        'location': '104 Bermondsey St, London SE1 3UB',
        'agenda': 'Final snagging sign-off. Practical completion certificate. Post-mortem debrief.',
        'organizer': 'Tony Williams',
        'meeting_notes': 'All snagging items cleared. Client signed off practical completion certificate. Jose mentioned referral to Lobos Meat Bar in Borough Market. Gate 3 passed.',
        'action_items': '1. Issue retention release letter. 2. Follow up Lobos referral by Fri 29 Nov. 3. Request Google review from Jose Pizarro.',
    },
    {
        'title': 'Kerb Food — Initial Brief & Feasibility Discussion',
        'meeting_date': today + timedelta(days=10),
        'start_time': '15:00',
        'end_time': '16:00',
        'location': 'Seven Dials Market, 35 Earlham St WC2H 9LS',
        'agenda': 'Walk-around of proposed unit. Discuss brief, ventilation constraints, landlord approvals timeline, budget.',
        'organizer': 'Tony Williams',
        'meeting_notes': '',
        'action_items': '',
    },
]

first_client = Client.objects.first()
for d in meeting_data:
    d['client'] = first_client
    Meeting.objects.get_or_create(title=d['title'], meeting_date=d['meeting_date'], defaults=d)

print(f"Seeded {len(meeting_data)} meetings.")

# --- ESTIMATES ---
all_opps = list(Opportunity.objects.select_related('client').all()[:3])
est_data = [
    {
        'opportunity': all_opps[0],
        'client': all_opps[0].client,
        'title': f"{all_opps[0].client.brand_name} — Tender Estimate Rev 3",
        'prepared_by': 'Tony Williams',
        'demolition_stripout': Decimal('18500.00'),
        'joinery_bespoke_cost': Decimal('72000.00'),
        'mep_engineering_cost': Decimal('58000.00'),
        'finishes_drylining_cost': Decimal('44000.00'),
        'preliminaries_management_cost': Decimal('22000.00'),
        'contingency_percent': Decimal('7.50'),
        'target_margin_percent': Decimal('19.20'),
        'status': 'APPROVED',
    },
    {
        'opportunity': all_opps[1],
        'client': all_opps[1].client,
        'title': f"{all_opps[1].client.brand_name} — Initial BOQ Estimate",
        'prepared_by': 'Tony Williams',
        'demolition_stripout': Decimal('12000.00'),
        'joinery_bespoke_cost': Decimal('48000.00'),
        'mep_engineering_cost': Decimal('38000.00'),
        'finishes_drylining_cost': Decimal('32000.00'),
        'preliminaries_management_cost': Decimal('18000.00'),
        'contingency_percent': Decimal('7.50'),
        'target_margin_percent': Decimal('18.00'),
        'status': 'DRAFT',
    },
]

created_estimates = []
for d in est_data:
    est, created = Estimate.objects.get_or_create(title=d['title'], defaults=d)
    created_estimates.append(est)

print(f"Seeded {len(est_data)} estimates.")

# --- QUOTATIONS ---
approved_ests = Estimate.objects.filter(status='APPROVED')
for est in approved_ests[:1]:
    if not Quotation.objects.filter(estimate=est).exists():
        Quotation.objects.create(
            opportunity=est.opportunity,
            client=est.client,
            estimate=est,
            net_amount=est.quotation_subtotal,
            vat_amount=est.vat_amount,
            total_amount_inc_vat=est.grand_total_inc_vat,
            status='ISSUED',
            scope_summary=f"Turnkey commercial interior fit-out for {est.client.brand_name}. Comprising demolition and strip-out, bespoke joinery fabricated at SEI Wembley, full MEP mechanical and electrical installation, architectural finishes and drylining, preliminaries and site management.",
            sent_at=timezone.now() - timedelta(days=3),
        )
        print("Seeded 1 quotation.")

# --- NOTIFICATIONS ---
test_user = User.objects.filter(username='Test').first()
if test_user:
    notif_data = [
        {
            'title': 'Gate 1 Pending: KOKORO Wembley',
            'message': 'Gate 1 Technical Sign-Off has not been completed. Contract stage blocked until verified.',
            'is_read': False,
        },
        {
            'title': 'Task Overdue: Wembley Joinery Slot Confirmation',
            'message': 'Task "Confirm Wembley joinery slot — KOKORO Wembley" is 1 day overdue.',
            'is_read': False,
        },
        {
            'title': 'Meeting Tomorrow: PURESEOUL Oxford St Design Sign-Off',
            'message': 'Reminder: Design sign-off meeting at 10:00 tomorrow at 148 Oxford Street.',
            'is_read': False,
        },
        {
            'title': 'Opportunity Won: José Pizarro Gate 3 Signed',
            'message': 'Gate 3 Post-Mortem completed and signed off. Project marked as GATE_3_SIGNOFF.',
            'is_read': True,
        },
    ]
    for n in notif_data:
        InAppNotification.objects.get_or_create(
            user=test_user,
            title=n['title'],
            defaults=n
        )
    print(f"Seeded {len(notif_data)} notifications.")

# --- SYSTEM SETTINGS ---
settings_obj = SEISystemSettings.get_settings()
settings_obj.enable_strict_gate_enforcement = True
settings_obj.target_min_margin_percent = Decimal('18.00')
settings_obj.wembley_joinery_weekly_hours = 240
settings_obj.save()
print("System settings confirmed.")

print("\n✅ All activity seed data loaded successfully!")

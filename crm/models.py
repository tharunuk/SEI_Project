from django.db import models
from django.utils import timezone
from django.core.validators import MinValueValidator, MaxValueValidator
from django.contrib.auth.models import User
from decimal import Decimal
import json

# ==========================================
# 1. CLIENTS & CONTACTS
# ==========================================

class Client(models.Model):
    CLIENT_TYPES = [
        ('RETAIL', 'Retail Flagship / Boutique Store'),
        ('RESTAURANT', 'Restaurant / Hospitality (Commercial Kitchen)'),
        ('CAFE', 'Coffee Shop / Bakery / Fast Casual'),
        ('COMMERCIAL_OFFICE', 'Commercial Office / Creative Studio'),
        ('LEISURE', 'Leisure & Wellness Venue'),
    ]

    client_code = models.CharField(max_length=50, unique=True, blank=True, null=True, help_text="e.g. SEI-CL-001")
    user = models.OneToOneField(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='client_account',
        help_text="Customer login account linked to this client organization"
    )

    name = models.CharField(max_length=200, help_text="Company or legal trading name")
    brand_name = models.CharField(max_length=150, help_text="Consumer brand name (e.g., PURESEOUL, KOKORO)")
    client_type = models.CharField(max_length=50, choices=CLIENT_TYPES, default='RETAIL')
    website = models.URLField(blank=True, null=True)
    headquarters = models.CharField(max_length=255, default="London, UK")
    locations_count = models.IntegerField(default=1, help_text="Number of active or planned UK branches")
    primary_contact_name = models.CharField(max_length=150, blank=True)
    primary_email = models.EmailField(blank=True)
    primary_phone = models.CharField(max_length=50, blank=True)
    account_owner = models.CharField(max_length=100, default="Tony Williams")
    assigned_agent = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='managed_clients',
        help_text="Appointed SEI staff member / agent for this client"
    )
    notes = models.TextField(blank=True)
    is_archived = models.BooleanField(default=False)
    
    # AI Research Engine Output
    ai_research_summary = models.TextField(blank=True, help_text="AI-crawled brand overview, store rollout strategy & fit-out needs")
    ai_research_tags = models.CharField(max_length=255, blank=True, help_text="Comma-separated AI tags")
    ai_research_last_run = models.DateTimeField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['brand_name', 'name']

    def save(self, *args, **kwargs):
        if not self.client_code:
            last_id = Client.objects.count() + 1
            self.client_code = f"SEI-CL-{last_id:03d}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.brand_name} ({self.name})" if self.brand_name != self.name else self.name


class Contact(models.Model):
    ROLES = [
        ('DIRECTOR', 'Managing Director / Founder'),
        ('HEAD_OF_PROPERTY', 'Head of Property / Estates'),
        ('OPERATIONS_MGR', 'Operations / Retail Director'),
        ('PROJECT_DIR', 'Client Project Manager'),
        ('ARCHITECT', 'Client Architect / Concept Designer'),
        ('LANDLORD_REP', 'Landlord Surveyor / Building Manager'),
    ]

    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='contacts')
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    role = models.CharField(max_length=50, choices=ROLES, default='OPERATIONS_MGR')
    email = models.EmailField()
    phone = models.CharField(max_length=50, blank=True)
    is_primary = models.BooleanField(default=False)
    preferences = models.CharField(max_length=255, blank=True, help_text="Contact preferences (e.g. Email first, Site visits Fridays)")
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.first_name} {self.last_name} - {self.get_role_display()} ({self.client.brand_name})"


# ==========================================
# 2. ENQUIRIES (LEAD MANAGEMENT)
# ==========================================

class Enquiry(models.Model):
    STATUS_CHOICES = [
        ('NEW', 'New Enquiry'),
        ('CONTACTED', 'Initial Contact Made'),
        ('QUALIFIED', 'Qualified Lead'),
        ('MEETING_SCHEDULED', 'Meeting / Site Visit Booked'),
        ('ESTIMATING', 'In Estimating'),
        ('QUOTATION_SENT', 'Quotation Sent'),
        ('WON', 'Converted to Contract'),
        ('LOST', 'Closed Lost'),
    ]

    PRIORITY_CHOICES = [
        ('LOW', 'Low Priority'),
        ('MEDIUM', 'Medium Priority'),
        ('HIGH', 'High Priority'),
        ('URGENT', 'Urgent Attention'),
    ]

    enquiry_number = models.CharField(max_length=50, unique=True, blank=True, null=True)
    company_name = models.CharField(max_length=200)
    contact_person = models.CharField(max_length=150)
    email = models.EmailField()
    phone = models.CharField(max_length=50, blank=True)
    project_name = models.CharField(max_length=255)
    project_type = models.CharField(max_length=50, choices=Client.CLIENT_TYPES, default='RETAIL')
    project_location = models.CharField(max_length=255, default="London, UK")
    estimated_value = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('100000.00'))
    approx_floor_area = models.PositiveIntegerField(default=1500, help_text="Usable area in Sq Ft")
    enquiry_source = models.CharField(max_length=100, default="Client Referral (Word of Mouth)")
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='MEDIUM')
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='NEW')
    description = models.TextField(blank=True)
    assigned_to = models.CharField(max_length=100, default="Tony Williams")

    # Linked CRM entities upon conversion
    converted_client = models.ForeignKey(Client, on_delete=models.SET_NULL, null=True, blank=True, related_name='originating_enquiries')
    converted_opportunity = models.ForeignKey('Opportunity', on_delete=models.SET_NULL, null=True, blank=True, related_name='originating_enquiry')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name_plural = "Enquiries"

    def save(self, *args, **kwargs):
        if not self.enquiry_number:
            year = timezone.now().year
            count = Enquiry.objects.filter(created_at__year=year).count() + 1
            self.enquiry_number = f"ENQ-{year}-{count:03d}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"[{self.enquiry_number}] {self.company_name} - {self.project_name}"


# ==========================================
# 3. OPPORTUNITIES & SALES PIPELINE (KANBAN)
# ==========================================

class Opportunity(models.Model):
    STAGES = [
        ('NEW_ENQUIRY', '1. New Enquiry & Triage'),
        ('SITE_VISIT', '2. Site Visit & Plaud AI Brief'),
        ('QUALIFIED', '3. Qualified & Scope Defined'),
        ('ESTIMATING_DESIGN', '4. Estimating & Joinery Take-off'),
        ('GATE_1_REVIEW', '5. Gate 1: Utility & Design Check'),
        ('QUOTATION_SENT', '6. Quotation Sent & Review'),
        ('GATE_2_CLEARANCE', '7. Gate 2: Statutory Clearances (LtA)'),
        ('CONTRACT_WON', '8. Contract Won & Mobilisation'),
        ('PROJECT_DELIVERY', '9. Live Site Delivery (In-House Trades)'),
        ('GATE_3_SIGNOFF', '10. Gate 3: Practical Completion / Won'),
        ('CLOSED_LOST', '11. Closed Lost'),
    ]

    PROJECT_TYPES = Client.CLIENT_TYPES

    LEAD_SOURCES = [
        ('CLIENT_REFERRAL', 'Client Referral (Word of Mouth)'),
        ('REPEAT_CLIENT', 'Repeat Brand Rollout'),
        ('DIRECT_INBOUND', 'Direct Inbound / SEI Website'),
        ('ARCHITECT_PARTNER', 'Architect / Design Partner'),
        ('ESTATES_BROKER', 'Commercial Property Broker'),
    ]

    opp_number = models.CharField(max_length=50, unique=True, blank=True, null=True)
    title = models.CharField(max_length=250, help_text="e.g., PURESEOUL - Oxford Street Flagship Fit-Out")
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='opportunities')
    primary_contact = models.ForeignKey(Contact, on_delete=models.SET_NULL, null=True, blank=True)
    
    stage = models.CharField(max_length=50, choices=STAGES, default='NEW_ENQUIRY')
    project_type = models.CharField(max_length=50, choices=PROJECT_TYPES, default='RETAIL')
    
    site_address = models.CharField(max_length=255, default="Central London")
    square_footage = models.PositiveIntegerField(default=1500, help_text="Usable area in Sq Ft")
    
    estimated_value = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('125000.00'))
    target_margin_percent = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('18.50'))
    win_probability = models.PositiveIntegerField(default=50, validators=[MinValueValidator(0), MaxValueValidator(100)])
    expected_close_date = models.DateField(null=True, blank=True)
    
    lead_source = models.CharField(max_length=50, choices=LEAD_SOURCES, default='CLIENT_REFERRAL')
    lead_owner = models.CharField(max_length=100, default="Tony Williams")
    
    target_site_start = models.DateField(null=True, blank=True)
    target_handover_date = models.DateField(null=True, blank=True)
    
    # Plaud AI & Site Notes
    plaud_site_audio_summary = models.TextField(blank=True, help_text="Plaud AI transcription & site meeting summary")
    scope_of_works_brief = models.TextField(blank=True, help_text="Client brief & detailed scope requirements")
    
    # Next Action & Sales Follow-Up Nudges
    next_action_description = models.CharField(max_length=255, default="Review architectural drawings and arrange site survey")
    next_action_due_date = models.DateField(default=timezone.now)
    next_action_owner = models.CharField(max_length=100, default="Tony Williams")
    is_nudge_overdue = models.BooleanField(default=False)
    lost_reason = models.TextField(blank=True)

    # External assets
    sharepoint_folder_url = models.CharField(max_length=500, blank=True, default="https://seiuk.sharepoint.com/projects/SEI-PROJ-")
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']
        verbose_name_plural = "Opportunities"

    def save(self, *args, **kwargs):
        if not self.opp_number:
            year = timezone.now().year
            count = Opportunity.objects.filter(created_at__year=year).count() + 1
            self.opp_number = f"OPP-{year}-{count:03d}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"[{self.opp_number}] {self.title} (£{self.estimated_value:,.0f})"


# ==========================================
# 4. THREE PIPELINE QUALITY GATES (HARDCODED)
# ==========================================

class Gate1Handover(models.Model):
    POWER_OPTIONS = [
        ('PENDING_CHECK', 'Pending Survey / Unverified'),
        ('SINGLE_PHASE', 'Single Phase (Adequate for light retail only)'),
        ('THREE_PHASE_CONFIRMED', '3-Phase Power Verified (Mandatory for Commercial Kitchens & Heavy HVAC)'),
        ('UPGRADE_REQUIRED', 'Upgrade Required (Application submitted to UK Power Networks)'),
    ]

    GAS_OPTIONS = [
        ('PENDING_CHECK', 'Pending Survey / Unverified'),
        ('ADEQUATE_METER', 'Gas Meter Capacity Confirmed Adequate (e.g. U16/U25/U40)'),
        ('NOT_APPLICABLE', 'N/A - All Electric Induction / Eco Concept'),
        ('UPGRADE_REQUIRED', 'Gas Supply Upgrade Needed from Cadent/SGN'),
    ]

    WATER_OPTIONS = [
        ('CONFIRMED_ADEQUATE', 'Water Supply & Commercial Drainage Sump Verified'),
        ('PENDING_TEST', 'Pending Water Pressure & Grease Trap Check'),
        ('GREASE_TRAP_UPGRADE', 'New Bio-Dosing / Grease Trap Installation Required'),
    ]

    DESIGN_STATUS = [
        ('NOT_STARTED', 'Not Started'),
        ('CONCEPT_STAGE', 'Concept Sketches Only'),
        ('DETAILED_PACK_READY', 'Detailed Technical Pack Complete (In-House Team)'),
        ('LANDLORD_APPROVED', 'Signed Off by Client & Landlord Architect'),
    ]

    opportunity = models.OneToOneField(Opportunity, on_delete=models.CASCADE, related_name='gate1_handover')
    incoming_power_status = models.CharField(max_length=60, choices=POWER_OPTIONS, default='PENDING_CHECK')
    power_notes = models.CharField(max_length=255, blank=True)
    gas_meter_status = models.CharField(max_length=60, choices=GAS_OPTIONS, default='PENDING_CHECK')
    water_drainage_status = models.CharField(max_length=60, choices=WATER_OPTIONS, default='PENDING_TEST')
    design_pack_status = models.CharField(max_length=60, choices=DESIGN_STATUS, default='CONCEPT_STAGE')
    joinery_workshop_capacity_reserved = models.BooleanField(default=False)
    mep_engineering_scope_signed_off = models.BooleanField(default=False)
    passed = models.BooleanField(default=False)
    verified_by = models.CharField(max_length=100, blank=True, default="")
    verification_date = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    def evaluate_gate(self):
        power_ok = self.incoming_power_status in ['THREE_PHASE_CONFIRMED', 'SINGLE_PHASE']
        design_ok = self.design_pack_status in ['DETAILED_PACK_READY', 'LANDLORD_APPROVED']
        water_ok = self.water_drainage_status in ['CONFIRMED_ADEQUATE']
        mep_ok = self.mep_engineering_scope_signed_off
        joinery_ok = self.joinery_workshop_capacity_reserved
        self.passed = bool(power_ok and design_ok and water_ok and mep_ok and joinery_ok)
        return self.passed

    def save(self, *args, **kwargs):
        self.evaluate_gate()
        super().save(*args, **kwargs)


class Gate2Clearance(models.Model):
    CLEARANCE_STATUS = [
        ('NOT_REQUIRED', 'Exempt / Not Required'),
        ('IN_PREPARATION', 'Documents in Preparation'),
        ('SUBMITTED_COUNCIL', 'Submitted to Council / Planning Authority'),
        ('LANDLORD_LEGAL_REVIEW', 'Under Landlord Legal Review'),
        ('FORMALLY_GRANTED', 'Formally Granted / Consent Order Issued'),
        ('CONDITIONS_PENDING', 'Approved with Pre-Commencement Conditions'),
    ]

    opportunity = models.OneToOneField(Opportunity, on_delete=models.CASCADE, related_name='gate2_clearance')
    is_listed_property = models.BooleanField(default=False)
    listed_building_consent = models.CharField(max_length=60, choices=CLEARANCE_STATUS, default='NOT_REQUIRED')
    listed_consent_deadline = models.DateField(null=True, blank=True)
    license_to_alter_status = models.CharField(max_length=60, choices=CLEARANCE_STATUS, default='IN_PREPARATION')
    license_to_alter_target_date = models.DateField(null=True, blank=True)
    party_wall_status = models.CharField(max_length=60, choices=CLEARANCE_STATUS, default='NOT_REQUIRED')
    building_control_lodged = models.BooleanField(default=False)
    cdm_principal_contractor_signed = models.BooleanField(default=True)
    passed = models.BooleanField(default=False)
    notes = models.TextField(blank=True)

    def evaluate_gate(self):
        lta_ok = self.license_to_alter_status in ['FORMALLY_GRANTED', 'NOT_REQUIRED']
        listed_ok = (not self.is_listed_property) or (self.listed_building_consent in ['FORMALLY_GRANTED', 'EXEMPT'])
        pw_ok = self.party_wall_status in ['FORMALLY_GRANTED', 'NOT_REQUIRED']
        bc_ok = self.building_control_lodged
        cdm_ok = self.cdm_principal_contractor_signed
        self.passed = bool(lta_ok and listed_ok and pw_ok and bc_ok and cdm_ok)
        return self.passed

    def save(self, *args, **kwargs):
        self.evaluate_gate()
        super().save(*args, **kwargs)


class Gate3PostMortem(models.Model):
    opportunity = models.OneToOneField(Opportunity, on_delete=models.CASCADE, related_name='gate3_postmortem')
    client_practical_completion_signed = models.BooleanField(default=False)
    snagging_cleared_date = models.DateField(null=True, blank=True)
    final_reconciled_margin_percent = models.DecimalField(max_digits=5, decimal_places=2, default=18.5)
    value_engineering_decisions = models.TextField(blank=True)
    project_learnings = models.TextField(blank=True)
    joinery_quality_rating = models.IntegerField(default=5, validators=[MinValueValidator(1), MaxValueValidator(5)])
    passed = models.BooleanField(default=False)
    signed_off_by = models.CharField(max_length=100, default="Tony Williams")
    signoff_date = models.DateField(null=True, blank=True)

    def evaluate_gate(self):
        has_ve = len(self.value_engineering_decisions.strip()) > 10
        has_learnings = len(self.project_learnings.strip()) > 10
        self.passed = bool(self.client_practical_completion_signed and has_ve and has_learnings)
        return self.passed

    def save(self, *args, **kwargs):
        self.evaluate_gate()
        super().save(*args, **kwargs)


# ==========================================
# 5. FOLLOW-UPS & TASKS
# ==========================================

class CRMTask(models.Model):
    PRIORITIES = [
        ('LOW', 'Low'),
        ('MEDIUM', 'Medium'),
        ('HIGH', 'High'),
        ('URGENT', 'Urgent'),
    ]

    STATUSES = [
        ('PENDING', 'Pending'),
        ('IN_PROGRESS', 'In Progress'),
        ('COMPLETED', 'Completed'),
        ('OVERDUE', 'Overdue'),
        ('CANCELLED', 'Cancelled'),
    ]

    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    priority = models.CharField(max_length=20, choices=PRIORITIES, default='MEDIUM')
    status = models.CharField(max_length=20, choices=STATUSES, default='PENDING')
    due_date = models.DateField()
    reminder_at = models.DateTimeField(null=True, blank=True)
    
    assigned_to = models.CharField(max_length=100, default="Tony Williams")
    client = models.ForeignKey(Client, on_delete=models.CASCADE, null=True, blank=True, related_name='tasks')
    enquiry = models.ForeignKey(Enquiry, on_delete=models.CASCADE, null=True, blank=True, related_name='tasks')
    opportunity = models.ForeignKey(Opportunity, on_delete=models.CASCADE, null=True, blank=True, related_name='crm_tasks')
    
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['due_date', '-priority']

    def is_overdue(self):
        return self.status != 'COMPLETED' and self.due_date < timezone.now().date()

    def __str__(self):
        return f"[{self.get_priority_display()}] {self.title} (Due: {self.due_date})"


# Legacy SalesNudge bridge model for backward compatibility with existing tests
class SalesNudge(models.Model):
    NUDGE_TYPES = [
        ('CALLBACK_PROMISED', 'Promised Client Callback / Touchpoint'),
        ('ESTIMATE_STALE', 'Tender Sent > 5 Days Without Follow-Up'),
        ('GATE_EXPIRING', 'Statutory Clearance Deadline Approaching'),
        ('SITE_VISIT_PREP', 'Plaud AI Audio Brief Pending Processing'),
    ]

    opportunity = models.ForeignKey(Opportunity, on_delete=models.CASCADE, related_name='sales_nudges')
    nudge_type = models.CharField(max_length=50, choices=NUDGE_TYPES, default='CALLBACK_PROMISED')
    message = models.CharField(max_length=255)
    due_date = models.DateField()
    assigned_to = models.CharField(max_length=100, default="Tony Williams")
    is_actioned = models.BooleanField(default=False)
    actioned_date = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['due_date']

    def __str__(self):
        return f"{self.get_nudge_type_display()} - {self.message}"


# ==========================================
# 6. MEETINGS & MEETING NOTES
# ==========================================

class Meeting(models.Model):
    STATUS_CHOICES = [
        ('SCHEDULED', 'Scheduled'),
        ('COMPLETED', 'Completed & Minutes Recorded'),
        ('RESCHEDULED', 'Rescheduled'),
        ('CANCELLED', 'Cancelled'),
    ]

    title = models.CharField(max_length=255)
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='meetings')
    contact = models.ForeignKey(Contact, on_delete=models.SET_NULL, null=True, blank=True, related_name='meetings')
    opportunity = models.ForeignKey(Opportunity, on_delete=models.SET_NULL, null=True, blank=True, related_name='meetings')
    organizer = models.CharField(max_length=100, default="Tony Williams")
    
    meeting_date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    location = models.CharField(max_length=255, default="On Site Survey / London")
    outlook_event_id = models.CharField(max_length=255, blank=True)
    
    agenda = models.TextField(blank=True)
    meeting_notes = models.TextField(blank=True, help_text="Detailed discussion records and survey notes")
    decisions = models.TextField(blank=True, help_text="Key agreed outcomes (e.g., induction cookers chosen)")
    action_items = models.TextField(blank=True, help_text="Who is doing what by when")
    next_follow_up_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='SCHEDULED')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-meeting_date', '-start_time']

    def __str__(self):
        return f"{self.title} with {self.client.brand_name} ({self.meeting_date})"


# ==========================================
# 7. FIT-OUT ESTIMATES & LINE ITEMS
# ==========================================

class Estimate(models.Model):
    STATUS_CHOICES = [
        ('DRAFT', 'Draft Preparation'),
        ('IN_REVIEW', 'Under Commercial Review'),
        ('APPROVED', 'Director Approved'),
        ('SUPERSEDED', 'Superseded by Revision'),
    ]

    estimate_number = models.CharField(max_length=50, unique=True, blank=True, null=True)
    opportunity = models.ForeignKey(Opportunity, on_delete=models.CASCADE, related_name='estimates')
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='estimates')
    title = models.CharField(max_length=255)
    version = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='DRAFT')
    prepared_by = models.CharField(max_length=100, default="Tony Williams")

    # Elemental Cost Breakdown (Direct Costs)
    demolition_stripout = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    joinery_bespoke_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    mep_engineering_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    finishes_drylining_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    preliminaries_management_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    
    contingency_percent = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('7.50'))
    contingency_value = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    
    total_direct_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    target_margin_percent = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('18.50'))
    quotation_subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'), help_text="Total price quoted to client before VAT")
    vat_rate_percent = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('20.00'))
    vat_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    grand_total_inc_vat = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))

    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-version', '-created_at']

    def calculate_totals(self):
        direct = (
            self.demolition_stripout +
            self.joinery_bespoke_cost +
            self.mep_engineering_cost +
            self.finishes_drylining_cost +
            self.preliminaries_management_cost
        )
        self.contingency_value = round(direct * (self.contingency_percent / Decimal('100.00')), 2)
        self.total_direct_cost = direct + self.contingency_value
        
        # Margin formula: Margin % = (Price - Cost) / Price => Price = Cost / (1 - Margin %)
        margin_factor = Decimal('1.00') - (self.target_margin_percent / Decimal('100.00'))
        if margin_factor > Decimal('0.00'):
            self.quotation_subtotal = round(self.total_direct_cost / margin_factor, 2)
        else:
            self.quotation_subtotal = self.total_direct_cost

        self.vat_amount = round(self.quotation_subtotal * (self.vat_rate_percent / Decimal('100.00')), 2)
        self.grand_total_inc_vat = self.quotation_subtotal + self.vat_amount

    def save(self, *args, **kwargs):
        if not self.estimate_number:
            year = timezone.now().year
            count = Estimate.objects.filter(created_at__year=year).count() + 1
            self.estimate_number = f"EST-{year}-{count:03d}"
        self.calculate_totals()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"[{self.estimate_number} v{self.version}] {self.title} (£{self.quotation_subtotal:,.0f})"


class EstimateLineItem(models.Model):
    estimate = models.ForeignKey(Estimate, on_delete=models.CASCADE, related_name='line_items')
    trade_section = models.CharField(max_length=100) # e.g. Strip-out, Wembley Joinery, MEP Engineering
    description = models.CharField(max_length=255)
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('1.00'))
    unit = models.CharField(max_length=30, default="item") # m2, item, nr, lm
    unit_rate = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    total_price = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))

    def save(self, *args, **kwargs):
        self.total_price = round(self.quantity * self.unit_rate, 2)
        super().save(*args, **kwargs)


# Legacy bridge model for EstimateAudit (maintains backward compatibility with tests)
class EstimateAudit(models.Model):
    opportunity = models.ForeignKey(Opportunity, on_delete=models.CASCADE, related_name='estimate_audits')
    file_name = models.CharField(max_length=255)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    demolition_stripout = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    joinery_bespoke_subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    mep_hvac_subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    finishes_drylining_flooring = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    preliminaries_management = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    contingency_sum = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    total_tender_value = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    risk_score = models.IntegerField(default=15)
    flagged_risks_json = models.TextField(default="[]")
    recommendations_json = models.TextField(default="[]")
    ai_status = models.CharField(max_length=50, default="VERIFIED_AUDITED")

    def get_flagged_risks(self):
        try:
            return json.loads(self.flagged_risks_json)
        except Exception:
            return []

    def get_recommendations(self):
        try:
            return json.loads(self.recommendations_json)
        except Exception:
            return []


# ==========================================
# 8. QUOTATIONS
# ==========================================

class Quotation(models.Model):
    STATUS_CHOICES = [
        ('DRAFT', 'Draft Quotation'),
        ('ISSUED', 'Issued to Client'),
        ('ACCEPTED', 'Accepted / Contract Signed'),
        ('REJECTED', 'Rejected / Value Engineering Requested'),
        ('EXPIRED', 'Validity Expired'),
    ]

    quote_number = models.CharField(max_length=50, unique=True, blank=True, null=True)
    opportunity = models.ForeignKey(Opportunity, on_delete=models.CASCADE, related_name='quotations')
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='quotations')
    estimate = models.ForeignKey(Estimate, on_delete=models.CASCADE, related_name='quotations')
    revision_number = models.PositiveIntegerField(default=1)
    
    issue_date = models.DateField(default=timezone.now)
    expiry_date = models.DateField()
    
    net_amount = models.DecimalField(max_digits=12, decimal_places=2)
    vat_amount = models.DecimalField(max_digits=12, decimal_places=2)
    total_amount_inc_vat = models.DecimalField(max_digits=12, decimal_places=2)
    
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='DRAFT')
    scope_summary = models.TextField(blank=True)
    payment_terms = models.TextField(default="Stage 1: 25% Deposit upon order confirmation\nStage 2: 35% 1st Fix MEP completion\nStage 3: 30% Joinery installation\nStage 4: 10% Practical Completion & O&M Handover")
    sent_at = models.DateTimeField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-issue_date', '-revision_number']

    def save(self, *args, **kwargs):
        if not self.quote_number:
            year = timezone.now().year
            count = Quotation.objects.filter(created_at__year=year).count() + 1
            self.quote_number = f"QTE-{year}-{count:03d}"
        if not self.expiry_date:
            self.expiry_date = timezone.now().date() + timezone.timedelta(days=30)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"[{self.quote_number} Rev {self.revision_number}] {self.client.brand_name} (£{self.net_amount:,.0f})"


# ==========================================
# 9. SCHEDULES OF WORKS (5-PHASE WBS)
# ==========================================

class ScheduleOfWorks(models.Model):
    opportunity = models.OneToOneField(Opportunity, on_delete=models.CASCADE, related_name='schedule_of_works')
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='schedules')
    total_duration_weeks = models.PositiveIntegerField(default=8)
    planned_start_date = models.DateField(null=True, blank=True)
    planned_handover_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"SOW: {self.opportunity.title} ({self.total_duration_weeks} Weeks)"


class WorkScheduleItem(models.Model):
    PHASE_CHOICES = [
        (1, 'Phase 1: Pre-Construction, Mobilisation & Strip-Out'),
        (2, 'Phase 2: 1st Fix MEP Engineering & Studwork'),
        (3, 'Phase 3: Wembley Workshop Joinery & Wall Finishes'),
        (4, 'Phase 4: 2nd Fix MEP, Joinery Fit & Signage'),
        (5, 'Phase 5: Testing, Snagging & Gate 3 Handover'),
    ]

    STATUS_CHOICES = [
        ('SCHEDULED', 'Scheduled'),
        ('IN_PROGRESS', 'In Progress on Site'),
        ('COMPLETED', 'Completed & Verified'),
        ('DELAYED', 'Delayed / Action Required'),
    ]

    schedule = models.ForeignKey(ScheduleOfWorks, on_delete=models.CASCADE, related_name='items')
    phase_number = models.PositiveSmallIntegerField(choices=PHASE_CHOICES, default=1)
    task_title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    responsible_team = models.CharField(max_length=100, default="In-House Site Trades")
    week_timeline = models.CharField(max_length=50, default="Week 1 - 2")
    planned_start = models.DateField(null=True, blank=True)
    planned_end = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='SCHEDULED')
    dependencies = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['phase_number', 'planned_start']


# ==========================================
# 10. DOCUMENTS VAULT
# ==========================================

class CRMDocument(models.Model):
    CATEGORIES = [
        ('DRAWING_CAD', 'Architectural / Design Pack Drawing'),
        ('ESTIMATE_EXCEL', 'Tender Estimate Spreadsheet (Excel)'),
        ('QUOTATION_PDF', 'Formal Commercial Quotation'),
        ('LICENSE_TO_ALTER', 'Landlord License to Alter (LtA)'),
        ('PARTY_WALL', 'Party Wall Award Notice'),
        ('CONTRACT_JCT', 'Commercial Fit-Out Contract (JCT / Bespoke)'),
        ('SOW_SCHEDULE', 'Schedule of Works Program'),
        ('MEETING_MINUTES', 'Site Survey & Meeting Minutes'),
    ]

    title = models.CharField(max_length=255)
    category = models.CharField(max_length=50, choices=CATEGORIES, default='DRAWING_CAD')
    file = models.FileField(upload_to='crm_vault/%Y/%m/')
    file_name = models.CharField(max_length=255)
    file_size_bytes = models.BigIntegerField(default=0)
    mime_type = models.CharField(max_length=100, default='application/octet-stream')
    
    client = models.ForeignKey(Client, on_delete=models.CASCADE, null=True, blank=True, related_name='vault_documents')
    opportunity = models.ForeignKey(Opportunity, on_delete=models.CASCADE, null=True, blank=True, related_name='vault_documents')
    enquiry = models.ForeignKey(Enquiry, on_delete=models.CASCADE, null=True, blank=True, related_name='vault_documents')
    uploaded_by = models.CharField(max_length=100, default="Tony Williams")
    
    extracted_text = models.TextField(blank=True, help_text="OCR / extracted text for AI RAG search")
    ai_summary = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.get_category_display()}] {self.title}"


# ==========================================
# 11. IN-APP NOTIFICATIONS
# ==========================================

class InAppNotification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=200)
    message = models.TextField()
    link_url = models.CharField(max_length=255, blank=True, default="/")
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']


# ==========================================
# 12. AUDIT LOGS & 5-DEPARTMENT FEEDS
# ==========================================

class AuditLog(models.Model):
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    action = models.CharField(max_length=100) # e.g. CREATE_ENQUIRY, UPDATE_GATE, AI_ASSISTED_TASK
    module_name = models.CharField(max_length=50) # e.g. ENQUIRIES, OPPORTUNITIES, ESTIMATES
    record_id = models.CharField(max_length=100, blank=True)
    description = models.TextField()
    ip_address = models.CharField(max_length=50, blank=True, default="127.0.0.1")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']


class DepartmentUpdate(models.Model):
    DEPARTMENTS = [
        ('DESIGN', 'Design & Space Planning'),
        ('SIGNAGE', 'Bespoke Signage & Brand Branding'),
        ('PLANNING', 'Planning & Statutory Clearances'),
        ('PROJECT_MANAGEMENT', 'Project Management & Site Logistics'),
        ('ENGINEERING', 'In-House Joinery Workshop & MEP Engineering'),
    ]

    opportunity = models.ForeignKey(Opportunity, on_delete=models.CASCADE, related_name='department_updates')
    department = models.CharField(max_length=50, choices=DEPARTMENTS)
    author_name = models.CharField(max_length=100)
    headline = models.CharField(max_length=200)
    details = models.TextField()
    sharepoint_asset_url = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.get_department_display()}] {self.headline}"


# ==========================================
# 13. SEI SYSTEM SETTINGS
# ==========================================

class SEISystemSettings(models.Model):
    company_name = models.CharField(max_length=150, default="South Eastern Interiors UK")
    office_address = models.CharField(max_length=255, default="29B Hallmark Trading Estates, Fourth Way, Wembley HA9 0LB")
    director_name = models.CharField(max_length=100, default="Tony Williams")
    director_email = models.EmailField(default="tony@seiuk.com")
    
    # Operational Quality Controls
    enable_strict_gate_enforcement = models.BooleanField(default=True)
    target_min_margin_percent = models.DecimalField(max_digits=5, decimal_places=2, default=18.00)
    standard_contingency_percent = models.DecimalField(max_digits=5, decimal_places=2, default=8.00)
    wembley_joinery_weekly_hours = models.PositiveIntegerField(default=240)
    
    # AI & Automation Toggles
    AI_PROVIDER_CHOICES = [
        ('BUILTIN', 'Built-in SEI Intelligence (Offline/Zero-Key)'),
        ('OPENAI', 'OpenAI API'),
        ('AZURE_OPENAI', 'Azure OpenAI (UK South)'),
    ]
    enable_ai_background_research = models.BooleanField(default=True)
    enable_ai_estimate_interrogation = models.BooleanField(default=True)
    enable_sales_nudges = models.BooleanField(default=True)
    ai_provider = models.CharField(max_length=20, choices=AI_PROVIDER_CHOICES, default='BUILTIN')
    ai_model_name = models.CharField(max_length=80, default='gpt-4o-mini')
    azure_openai_endpoint = models.URLField(blank=True)
    azure_openai_deployment = models.CharField(max_length=80, blank=True)

    # Microsoft Graph (Outlook & Calendar OAuth 2.0)
    ms_graph_tenant_id = models.CharField(max_length=120, blank=True)
    ms_graph_client_id = models.CharField(max_length=120, blank=True)
    ms_graph_redirect_uri = models.URLField(blank=True)
    ms_graph_connected = models.BooleanField(default=False)
    ms_graph_connected_email = models.EmailField(blank=True)
    ms_graph_last_sync = models.DateTimeField(null=True, blank=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "SEI System Setting & Page Control"
        verbose_name_plural = "SEI System Settings & Page Controls"

    @classmethod
    def get_settings(cls):
        obj, _ = cls.objects.get_or_create(id=1)
        return obj

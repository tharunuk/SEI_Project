from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from django.shortcuts import redirect
import csv
from django.http import HttpResponse

from crm.models import (
    Client, Contact, Opportunity, Gate1Handover, Gate2Clearance,
    Gate3PostMortem, EstimateAudit, DepartmentUpdate, SalesNudge, SEISystemSettings
)
from crm.services.ai_engine import SEIAIEngine

# ==========================================
# DJANGO ADMIN SITE BRANDING
# ==========================================
admin.site.site_header = "SEI UK — Fit-Out Operations Command"
admin.site.site_title = "SEI CRM Atelier Admin"
admin.site.index_title = "Wembley Commercial Fit-Out Control Center"


class BaseSEIAdmin(admin.ModelAdmin):
    class Media:
        css = {
            'all': ('admin/css/sei_admin_theme.css',)
        }


# ==========================================
# SYSTEM SETTINGS & PAGE CONTROLS ADMIN
# ==========================================
@admin.register(SEISystemSettings)
class SEISystemSettingsAdmin(BaseSEIAdmin):
    list_display = (
        'company_name',
        'director_name',
        'strict_gate_status_display',
        'target_min_margin_percent',
        'standard_contingency_percent',
        'wembley_joinery_weekly_hours',
        'updated_at'
    )
    fieldsets = (
        ('Company & Executive Contact', {
            'fields': ('company_name', 'office_address', 'director_name', 'director_email')
        }),
        ('Quality Gate Enforcements & Financial Controls', {
            'fields': (
                'enable_strict_gate_enforcement',
                'target_min_margin_percent',
                'standard_contingency_percent',
                'wembley_joinery_weekly_hours'
            ),
            'description': 'Control application-wide restrictions. Toggling strict gate enforcement relaxes or locks pipeline progression rules.'
        }),
        ('AI & Automation Engine Switches', {
            'fields': (
                'enable_ai_background_research',
                'enable_ai_estimate_interrogation',
                'enable_sales_nudges'
            )
        }),
    )

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def strict_gate_status_display(self, obj):
        if obj.enable_strict_gate_enforcement:
            return format_html('<span class="admin-badge-block">LOCKED (Strict Gates Enforced)</span>')
        return format_html('<span class="admin-badge-pass">RELAXED (Override Allowed)</span>')
    strict_gate_status_display.short_description = "Gate Enforcement"

    def has_add_permission(self, request):
        return request.user.is_superuser and SEISystemSettings.objects.count() == 0

    def has_delete_permission(self, request, obj=None):
        return False


# ==========================================
# INLINE DEFINITIONS
# ==========================================
class ContactInline(admin.TabularInline):
    model = Contact
    extra = 1
    fields = ('first_name', 'last_name', 'role', 'email', 'phone', 'is_primary')


class Gate1Inline(admin.StackedInline):
    model = Gate1Handover
    can_delete = False
    fields = (
        ('incoming_power_status', 'gas_meter_status'),
        ('water_drainage_status', 'design_pack_status'),
        ('joinery_workshop_capacity_reserved', 'mep_engineering_scope_signed_off'),
        ('passed', 'verified_by')
    )


class Gate2Inline(admin.StackedInline):
    model = Gate2Clearance
    can_delete = False
    fields = (
        ('is_listed_property', 'listed_building_consent'),
        ('license_to_alter_status', 'license_to_alter_target_date'),
        ('party_wall_status', 'building_control_lodged'),
        ('cdm_principal_contractor_signed', 'passed')
    )


class Gate3Inline(admin.StackedInline):
    model = Gate3PostMortem
    can_delete = False
    fields = (
        ('client_practical_completion_signed', 'passed'),
        'value_engineering_decisions',
        'project_learnings'
    )


class DepartmentUpdateInline(admin.TabularInline):
    model = DepartmentUpdate
    extra = 0
    fields = ('department', 'author_name', 'headline', 'created_at')
    readonly_fields = ('created_at',)


class EstimateAuditInline(admin.TabularInline):
    model = EstimateAudit
    extra = 0
    fields = ('file_name', 'total_tender_value', 'risk_score', 'uploaded_at')
    readonly_fields = ('uploaded_at',)


# ==========================================
# CLIENT ACCOUNT ADMIN
# ==========================================
@admin.register(Client)
class ClientAdmin(BaseSEIAdmin):
    list_display = (
        'brand_badge_display',
        'name',
        'client_type_pill',
        'locations_count',
        'primary_contact_name',
        'primary_email',
        'ai_status_display'
    )
    search_fields = ('brand_name', 'name', 'primary_contact_name', 'primary_email')
    list_filter = ('client_type',)
    inlines = [ContactInline]
    actions = ['action_trigger_ai_research']

    def brand_badge_display(self, obj):
        return format_html(
            '<strong style="color: #F5B700; font-family: monospace; font-size: 13px;">{}</strong>',
            obj.brand_name
        )
    brand_badge_display.short_description = "Brand Name"

    def client_type_pill(self, obj):
        return format_html(
            '<span style="padding: 2px 8px; background: rgba(255,255,255,0.06); border-radius: 4px; font-size: 11px;">{}</span>',
            obj.get_client_type_display()
        )
    client_type_pill.short_description = "Sector"

    def ai_status_display(self, obj):
        if obj.ai_research_summary:
            return format_html('<span class="admin-badge-pass">Synthesized ✓</span>')
        return format_html('<span class="admin-badge-alert">Pending Crawl</span>')
    ai_status_display.short_description = "AI Intelligence"

    @admin.action(description="⚡ Run Automated AI Brand Research on Selected Accounts")
    def action_trigger_ai_research(self, request, queryset):
        for client in queryset:
            res = SEIAIEngine.generate_client_research(client.brand_name, client.client_type, client.website)
            client.ai_research_summary = res['summary']
            client.ai_research_tags = res['tags']
            client.locations_count = res['locations_count']
            client.save()
        self.message_user(request, f"AI Research completed for {queryset.count()} client account(s).")


# ==========================================
# OPPORTUNITY (FIT-OUT DOSSIER) ADMIN
# ==========================================
@admin.register(Opportunity)
class OpportunityAdmin(BaseSEIAdmin):
    list_display = (
        'title_display',
        'brand_tag',
        'formatted_value',
        'rate_per_sqft',
        'stage_badge',
        'gate1_status_badge',
        'gate2_status_badge',
        'lead_owner',
        'updated_at'
    )
    list_filter = ('stage', 'project_type', 'lead_owner', 'lead_source')
    search_fields = ('title', 'client__brand_name', 'site_address')
    date_hierarchy = 'created_at'
    inlines = [Gate1Inline, Gate2Inline, Gate3Inline, DepartmentUpdateInline, EstimateAuditInline]
    actions = [
        'action_pass_gate1_override',
        'action_pass_gate2_override',
        'action_export_opportunities_csv'
    ]

    fieldsets = (
        ('Commercial Overview', {
            'fields': (
                'title',
                ('client', 'primary_contact'),
                ('project_type', 'stage'),
                ('site_address', 'square_footage'),
                ('estimated_value', 'target_margin_percent', 'win_probability')
            )
        }),
        ('Team & Program Timeline', {
            'fields': (
                ('lead_owner', 'lead_source'),
                ('target_site_start', 'target_handover_date'),
                ('next_action_description', 'next_action_due_date', 'next_action_owner')
            )
        }),
        ('Site Audio & Technical Scope', {
            'fields': (
                'plaud_site_audio_summary',
                'scope_of_works_brief'
            )
        }),
        ('Microsoft 365 Cloud Links', {
            'fields': (
                'sharepoint_folder_url',
                'excel_estimate_filename'
            )
        }),
    )

    def title_display(self, obj):
        return format_html('<strong>{}</strong>', obj.title)
    title_display.short_description = "Fit-Out Project"

    def brand_tag(self, obj):
        return format_html(
            '<span style="color: #F5B700; font-family: monospace; font-weight: 700;">{}</span>',
            obj.client.brand_name
        )
    brand_tag.short_description = "Brand"

    def formatted_value(self, obj):
        return format_html(
            '<span style="font-family: monospace; font-weight: 700; color: #F8FAFC;">£{:,.0f}</span>',
            obj.estimated_value
        )
    formatted_value.short_description = "Tender Value"

    def rate_per_sqft(self, obj):
        if obj.square_footage and obj.square_footage > 0:
            rate = float(obj.estimated_value) / float(obj.square_footage)
            return format_html('<span style="font-family: monospace;">£{:.0f}/sq ft</span>', rate)
        return "—"
    rate_per_sqft.short_description = "Rate"

    def stage_badge(self, obj):
        return format_html(
            '<span style="padding: 2px 8px; border-radius: 4px; font-size: 11px; background: rgba(37,99,235,0.15); color: #60A5FA;">{}</span>',
            obj.get_stage_display()
        )
    stage_badge.short_description = "Pipeline Stage"

    def gate1_status_badge(self, obj):
        g1 = getattr(obj, 'gate1_handover', None)
        if g1 and g1.passed:
            return format_html('<span class="admin-badge-pass">G1 PASS ✓</span>')
        return format_html('<span class="admin-badge-alert">G1 PENDING</span>')
    gate1_status_badge.short_description = "Gate 1"

    def gate2_status_badge(self, obj):
        g2 = getattr(obj, 'gate2_clearance', None)
        if g2 and g2.passed:
            return format_html('<span class="admin-badge-pass">G2 PASS ✓</span>')
        return format_html('<span class="admin-badge-alert">G2 PENDING</span>')
    gate2_status_badge.short_description = "Gate 2"

    @admin.action(description="🛡️ Manager Override: Validate Gate 1 Handover for Selected Deals")
    def action_pass_gate1_override(self, request, queryset):
        for opp in queryset:
            g1, _ = Gate1Handover.objects.get_or_create(opportunity=opp)
            g1.incoming_power_status = 'THREE_PHASE_CONFIRMED'
            g1.design_pack_status = 'DETAILED_PACK_READY'
            g1.water_drainage_status = 'CONFIRMED_ADEQUATE'
            g1.joinery_workshop_capacity_reserved = True
            g1.mep_engineering_scope_signed_off = True
            g1.verified_by = f"Admin Override ({request.user.username})"
            g1.save()
        self.message_user(request, f"Gate 1 validated for {queryset.count()} project(s).")

    @admin.action(description="⚖️ Manager Override: Validate Gate 2 Statutory Clearances for Selected Deals")
    def action_pass_gate2_override(self, request, queryset):
        for opp in queryset:
            g2, _ = Gate2Clearance.objects.get_or_create(opportunity=opp)
            g2.license_to_alter_status = 'FORMALLY_GRANTED'
            g2.party_wall_status = 'NOT_REQUIRED'
            g2.building_control_lodged = True
            g2.cdm_principal_contractor_signed = True
            g2.save()
        self.message_user(request, f"Gate 2 validated for {queryset.count()} project(s).")

    @admin.action(description="📥 Export Selected Projects as Standardized CSV")
    def action_export_opportunities_csv(self, request, queryset):
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="SEI_Selected_Opportunities.csv"'
        writer = csv.writer(response)
        writer.writerow(['ID', 'Brand', 'Title', 'Type', 'Stage', 'SqFt', 'Value', 'Gate1_Pass', 'Gate2_Pass'])
        for o in queryset:
            g1 = getattr(o, 'gate1_handover', None)
            g2 = getattr(o, 'gate2_clearance', None)
            writer.writerow([
                o.id, o.client.brand_name, o.title, o.get_project_type_display(),
                o.get_stage_display(), o.square_footage, f"{o.estimated_value:.2f}",
                g1.passed if g1 else False, g2.passed if g2 else False
            ])
        return response


# ==========================================
# QUALITY GATES ADMIN
# ==========================================
@admin.register(Gate1Handover)
class Gate1Admin(BaseSEIAdmin):
    list_display = ('opportunity', 'incoming_power_status', 'design_pack_status', 'passed', 'verified_by')
    list_filter = ('passed', 'incoming_power_status', 'design_pack_status')
    search_fields = ('opportunity__title', 'opportunity__client__brand_name')


@admin.register(Gate2Clearance)
class Gate2Admin(BaseSEIAdmin):
    list_display = ('opportunity', 'license_to_alter_status', 'party_wall_status', 'is_listed_property', 'passed')
    list_filter = ('passed', 'is_listed_property', 'license_to_alter_status')
    search_fields = ('opportunity__title', 'opportunity__client__brand_name')


@admin.register(Gate3PostMortem)
class Gate3Admin(BaseSEIAdmin):
    list_display = ('opportunity', 'client_practical_completion_signed', 'passed', 'signoff_date')
    list_filter = ('passed', 'client_practical_completion_signed')
    search_fields = ('opportunity__title', 'opportunity__client__brand_name')


# ==========================================
# AUDIT, STREAM & NUDGES ADMIN
# ==========================================
@admin.register(EstimateAudit)
class EstimateAuditAdmin(BaseSEIAdmin):
    list_display = ('file_name', 'opportunity', 'total_tender_value', 'risk_score_display', 'uploaded_at')
    list_filter = ('risk_score',)
    search_fields = ('file_name', 'opportunity__title')

    def risk_score_display(self, obj):
        if obj.risk_score < 35:
            return format_html('<span class="admin-badge-pass">{}% Low Risk</span>', obj.risk_score)
        elif obj.risk_score < 65:
            return format_html('<span class="admin-badge-alert">{}% Medium Risk</span>', obj.risk_score)
        return format_html('<span class="admin-badge-block">{}% High Risk</span>', obj.risk_score)
    risk_score_display.short_description = "AI Risk Score"


@admin.register(DepartmentUpdate)
class DepartmentUpdateAdmin(BaseSEIAdmin):
    list_display = ('opportunity', 'department', 'author_name', 'headline', 'created_at')
    list_filter = ('department', 'created_at')
    search_fields = ('headline', 'details', 'opportunity__title')


@admin.register(SalesNudge)
class SalesNudgeAdmin(BaseSEIAdmin):
    list_display = ('opportunity', 'nudge_type', 'message', 'due_date', 'assigned_to', 'is_actioned')
    list_filter = ('is_actioned', 'nudge_type', 'assigned_to')
    search_fields = ('message', 'opportunity__title')

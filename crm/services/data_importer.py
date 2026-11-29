import csv
import os
from decimal import Decimal
from datetime import timedelta
from django.utils import timezone
from django.conf import settings
from crm.models import (
    Client, Contact, Opportunity, Gate1Handover, Gate2Clearance,
    Gate3PostMortem, EstimateAudit, DepartmentUpdate, SalesNudge
)
from crm.services.ai_engine import SEIAIEngine

class SEIDataImporter:
    """
    Handles Kaggle Commercial Fit-Out & Salesforce CRM data imports,
    seeding the database with realistic London commercial interior projects.
    """

    @classmethod
    def load_seed_dataset(cls, csv_path=None):
        if not csv_path:
            csv_path = os.path.join(settings.BASE_DIR, 'crm', 'data', 'kaggle_commercial_crm_dataset.csv')
            
        if not os.path.exists(csv_path):
            return 0, f"CSV file not found at {csv_path}"

        imported_count = 0
        today = timezone.now().date()

        with open(csv_path, mode='r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                brand = row['Brand_Name'].strip()
                company_name = row['Company_Name'].strip()
                client_type = row.get('Client_Type', 'RETAIL')
                
                # 1. Client / Account
                client, created = Client.objects.get_or_create(
                    brand_name=brand,
                    defaults={
                        'name': company_name,
                        'client_type': client_type,
                        'website': row.get('Website', ''),
                        'headquarters': row.get('Headquarters', 'London, UK'),
                        'locations_count': int(row.get('Location_Count', 1)),
                        'primary_contact_name': f"{row.get('Contact_First', '')} {row.get('Contact_Last', '')}",
                        'primary_email': row.get('Contact_Email', ''),
                        'primary_phone': row.get('Contact_Phone', ''),
                    }
                )

                # Run AI research if not already populated
                if not client.ai_research_summary:
                    research = SEIAIEngine.generate_client_research(brand, client_type, row.get('Website', ''))
                    client.ai_research_summary = research['summary']
                    client.ai_research_tags = research['tags']
                    client.ai_research_last_run = research['timestamp']
                    client.save()

                # 2. Contact
                contact, _ = Contact.objects.get_or_create(
                    client=client,
                    email=row.get('Contact_Email', ''),
                    defaults={
                        'first_name': row.get('Contact_First', 'Tony'),
                        'last_name': row.get('Contact_Last', 'Contact'),
                        'role': row.get('Contact_Role', 'OPERATIONS_MGR'),
                        'phone': row.get('Contact_Phone', '02079460000'),
                        'is_primary': True
                    }
                )

                # 3. Opportunity
                opp_title = row['Opportunity_Title'].strip()
                sqft = int(row.get('Square_Footage', 1500))
                value = Decimal(row.get('Estimated_Value', '120000.00'))
                stage = row.get('Stage', 'ENQUIRY')
                
                opp, opp_created = Opportunity.objects.get_or_create(
                    title=opp_title,
                    client=client,
                    defaults={
                        'primary_contact': contact,
                        'project_type': row.get('Project_Type', 'RETAIL'),
                        'site_address': row.get('Site_Address', 'Central London'),
                        'square_footage': sqft,
                        'estimated_value': value,
                        'target_margin_percent': Decimal(row.get('Target_Margin', '18.5')),
                        'stage': stage,
                        'lead_source': row.get('Lead_Source', 'CLIENT_REFERRAL'),
                        'lead_owner': row.get('Lead_Owner', 'Tony Williams'),
                        'target_site_start': today + timedelta(days=14),
                        'target_handover_date': today + timedelta(days=70),
                        'scope_of_works_brief': f"Turnkey commercial fit-out for {brand} comprising bespoke joinery counters, partition walls, full MEP mechanical/electrical distribution, and brand architectural finishes.",
                        'plaud_site_audio_summary': f"Initial site survey with {contact.first_name}: Client prioritizes 8-week turnaround. Wembley joinery unit to build front counter off-site. Key check on incoming power capacity required.",
                        'next_action_description': "Confirm Landlord License to Alter status and review estimate breakdown",
                        'next_action_due_date': today + timedelta(days=3),
                        'next_action_owner': "Tony Williams"
                    }
                )

                # 4. Gate 1 Handover
                gate1, _ = Gate1Handover.objects.get_or_create(
                    opportunity=opp,
                    defaults={
                        'incoming_power_status': row.get('Power_Status', 'THREE_PHASE_CONFIRMED'),
                        'gas_meter_status': row.get('Gas_Status', 'ADEQUATE_METER'),
                        'water_drainage_status': 'CONFIRMED_ADEQUATE',
                        'design_pack_status': row.get('Design_Status', 'DETAILED_PACK_READY'),
                        'joinery_workshop_capacity_reserved': stage in ['GATE_1_REVIEW', 'GATE_2_CLEARANCE', 'CONTRACT_WON', 'PROJECT_DELIVERY', 'GATE_3_SIGNOFF', 'CLOSED_WON'],
                        'mep_engineering_scope_signed_off': stage in ['GATE_1_REVIEW', 'GATE_2_CLEARANCE', 'CONTRACT_WON', 'PROJECT_DELIVERY', 'GATE_3_SIGNOFF', 'CLOSED_WON'],
                        'verified_by': 'Tony Williams' if stage != 'ENQUIRY' else '',
                        'verification_date': timezone.now() if stage != 'ENQUIRY' else None
                    }
                )
                gate1.evaluate_gate()
                gate1.save()

                # 5. Gate 2 Statutory Clearances
                is_listed = row.get('Listed_Building', 'False').lower() == 'true'
                lta_status = row.get('License_To_Alter', 'IN_PREPARATION')
                pw_status = row.get('Party_Wall', 'NOT_REQUIRED')
                
                gate2, _ = Gate2Clearance.objects.get_or_create(
                    opportunity=opp,
                    defaults={
                        'is_listed_property': is_listed,
                        'listed_building_consent': 'FORMALLY_GRANTED' if is_listed and stage in ['PROJECT_DELIVERY', 'GATE_3_SIGNOFF', 'CLOSED_WON'] else ('SUBMITTED_COUNCIL' if is_listed else 'NOT_REQUIRED'),
                        'listed_consent_deadline': today + timedelta(days=21) if is_listed else None,
                        'license_to_alter_status': lta_status,
                        'license_to_alter_target_date': today + timedelta(days=10),
                        'landlord_solicitor_contact': 'Ashurst LLP / Landlord Estates Legal',
                        'party_wall_status': pw_status,
                        'party_wall_surveyor': 'Delva Patman Redler LLP' if pw_status != 'NOT_REQUIRED' else '',
                        'building_control_lodged': stage in ['CONTRACT_WON', 'PROJECT_DELIVERY', 'GATE_3_SIGNOFF', 'CLOSED_WON'],
                        'cdm_principal_contractor_signed': True
                    }
                )
                gate2.evaluate_gate()
                gate2.save()

                # 6. Gate 3 Post-Mortem (if won or complete)
                if stage in ['GATE_3_SIGNOFF', 'CLOSED_WON']:
                    gate3, _ = Gate3PostMortem.objects.get_or_create(
                        opportunity=opp,
                        defaults={
                            'client_practical_completion_signed': True,
                            'snagging_cleared_date': today - timedelta(days=5),
                            'final_reconciled_margin_percent': Decimal('19.4'),
                            'value_engineering_decisions': f"Substituted imported Italian marble counter for engineered quartz with identical veining, saving £8,400 with zero client aesthetic compromise. Fabricated bespoke LED ceiling rafts in Wembley workshop instead of specialist supplier.",
                            'project_learnings': f"Incoming power check completed 3 weeks early prevented Cadent supply abortive delays. In-house joinery delivery cut 10 days off standard site program. Client requested expansion rollout for subsequent branch.",
                            'joinery_quality_rating': 5,
                            'client_relationship_health': 5,
                            'referral_opportunity_identified': True,
                            'signed_off_by': "Tony Williams",
                            'signoff_date': today - timedelta(days=2)
                        }
                    )
                    gate3.evaluate_gate()
                    gate3.save()

                # 7. Seed Sample Estimate Audit
                if not opp.estimate_audits.exists():
                    audit_res = SEIAIEngine.interrogate_estimate(
                        file_data_or_name=f"{brand}_Tender_Cost_Plan_Rev2.xlsx",
                        project_type=opp.project_type,
                        square_footage=opp.square_footage,
                        tender_value=float(opp.estimated_value)
                    )
                    import json
                    EstimateAudit.objects.create(
                        opportunity=opp,
                        file_name=f"{brand}_Tender_Cost_Plan_Rev2.xlsx",
                        demolition_stripout=Decimal(str(audit_res['breakdown']['demolition_stripout'])),
                        joinery_bespoke_subtotal=Decimal(str(audit_res['breakdown']['joinery_bespoke_subtotal'])),
                        mep_hvac_subtotal=Decimal(str(audit_res['breakdown']['mep_hvac_subtotal'])),
                        finishes_drylining_flooring=Decimal(str(audit_res['breakdown']['finishes_drylining_flooring'])),
                        preliminaries_management=Decimal(str(audit_res['breakdown']['preliminaries_management'])),
                        contingency_sum=Decimal(str(audit_res['breakdown']['contingency_sum'])),
                        total_tender_value=Decimal(str(audit_res['breakdown']['total_tender_value'])),
                        risk_score=audit_res['risk_score'],
                        flagged_risks_json=json.dumps(audit_res['risks']),
                        recommendations_json=json.dumps(audit_res['recommendations']),
                        ai_status="AUDITED_VERIFIED"
                    )

                # 8. Department Updates (Design, Signage, Planning, PM, Engineering)
                if not opp.department_updates.exists():
                    DepartmentUpdate.objects.create(
                        opportunity=opp,
                        department='DESIGN',
                        author_name='Elena Vance (Head of Design)',
                        headline='3D Concept Visualisation & Material Board Approved',
                        details=f'Client approved the warm oak palette and fluted timber accents. CAD drawings uploaded to SharePoint for joinery fabrication.',
                        sharepoint_asset_url=f"https://seiuk.sharepoint.com/projects/SEI-PROJ-{opp.id}/Design"
                    )
                    DepartmentUpdate.objects.create(
                        opportunity=opp,
                        department='ENGINEERING',
                        author_name='Devon Patel (MEP Lead)',
                        headline='Incoming Services Inspection Completed',
                        details=f'Basement switchroom survey confirms incoming 3-phase capacity. Sub-meter requirement logged with landlord.',
                        sharepoint_asset_url=f"https://seiuk.sharepoint.com/projects/SEI-PROJ-{opp.id}/MEP"
                    )

                # 9. Sales Nudge
                if not opp.sales_nudges.exists():
                    SalesNudge.objects.create(
                        opportunity=opp,
                        nudge_type='CALLBACK_PROMISED',
                        message=f"Follow up with {contact.first_name} regarding contract execution and site possession date.",
                        due_date=today + timedelta(days=2),
                        assigned_to="Tony Williams"
                    )

                imported_count += 1

        return imported_count, f"Successfully imported and seeded {imported_count} commercial fit-out projects!"

import json
import logging
import os
import sys
import urllib.error
import urllib.request
from decimal import Decimal
from django.db.models import Sum, Avg

logger = logging.getLogger(__name__)


class AIProviderClient:
    """
    Configurable LLM adapter supporting:
    - Built-in SEI Intelligence (offline / zero-key fallback)
    - Standard OpenAI API (OPENAI_API_KEY)
    - Azure OpenAI UK South (AZURE_OPENAI_API_KEY + AZURE_OPENAI_ENDPOINT + AZURE_OPENAI_DEPLOYMENT)
    Uses Python stdlib urllib so no extra SDK dependency is required.
    """

    @staticmethod
    def resolve_config():
        from crm.models import SEISystemSettings
        settings_obj = SEISystemSettings.get_settings()

        provider = os.environ.get('AI_PROVIDER', settings_obj.ai_provider or 'BUILTIN').upper()
        model_name = os.environ.get('AI_MODEL_NAME', settings_obj.ai_model_name or 'gpt-4o-mini')
        openai_key = os.environ.get('OPENAI_API_KEY', '').strip()
        azure_key = os.environ.get('AZURE_OPENAI_API_KEY', '').strip()
        azure_endpoint = (os.environ.get('AZURE_OPENAI_ENDPOINT') or settings_obj.azure_openai_endpoint or '').strip().rstrip('/')
        azure_deployment = (os.environ.get('AZURE_OPENAI_DEPLOYMENT') or settings_obj.azure_openai_deployment or model_name).strip()
        azure_api_version = os.environ.get('AZURE_OPENAI_API_VERSION', '2024-06-01').strip()

        return {
            'provider': provider,
            'model_name': model_name,
            'openai_key': openai_key,
            'azure_key': azure_key,
            'azure_endpoint': azure_endpoint,
            'azure_deployment': azure_deployment,
            'azure_api_version': azure_api_version,
            'is_live_llm_ready': (
                (provider == 'OPENAI' and bool(openai_key)) or
                (provider == 'AZURE_OPENAI' and bool(azure_key) and bool(azure_endpoint) and bool(azure_deployment))
            ),
        }

    @staticmethod
    def build_crm_context(user=None):
        from crm.models import Opportunity, Enquiry, CRMTask, Meeting, SEISystemSettings

        is_staff = user.is_staff if user and user.is_authenticated else True
        if is_staff:
            opps = Opportunity.objects.select_related('client').all()
        else:
            opps = Opportunity.objects.select_related('client').filter(client__user=user)

        total_val = opps.exclude(stage='CLOSED_LOST').aggregate(Sum('estimated_value'))['estimated_value__sum'] or Decimal('0.00')
        lines = [
            f"User Role: {'SEI Staff' if is_staff else 'External Client Portal User'}",
            f"Active Opportunities ({opps.count()}): Total Value £{total_val:,.0f}",
        ]
        for opp in opps[:10]:
            margin_part = f", Margin {opp.target_margin_percent}%" if is_staff else ""
            lines.append(
                f"- {opp.opp_number} | {opp.client.brand_name}: {opp.title} | Stage: {opp.get_stage_display()} | £{opp.estimated_value:,.0f}{margin_part}"
            )

        if is_staff:
            settings_obj = SEISystemSettings.get_settings()
            avg_margin = opps.exclude(stage='CLOSED_LOST').aggregate(Avg('target_margin_percent'))['target_margin_percent__avg'] or 0
            lines.append(f"Portfolio Avg Margin: {avg_margin:.1f}% (Min Target: {settings_obj.target_min_margin_percent}%)")
            lines.append(f"Open Enquiries: {Enquiry.objects.exclude(status__in=['WON', 'LOST']).count()}")
            lines.append(f"Pending Tasks: {CRMTask.objects.filter(status__in=['PENDING', 'IN_PROGRESS']).count()}")
            lines.append(f"Total Meetings: {Meeting.objects.count()}")

        return "\n".join(lines)

    @classmethod
    def ask_llm(cls, query, user=None, history=None):
        if 'test' in sys.argv:
            return None
        cfg = cls.resolve_config()
        if not cfg['is_live_llm_ready']:
            return None

        is_staff = user.is_staff if user and user.is_authenticated else True
        system_prompt = (
            "You are the friendly, helpful SEI AI Business Assistant for South Eastern Interiors UK "
            "(commercial interior fit-out, Wembley joinery workshop, direct MEP trades, Gate 1-3 quality workflow). "
            "Chat warmly and naturally in British English, using GBP (£) and ONLY the provided CRM snapshot for business facts. "
        )
        system_prompt += (
            " Be a warm, natural conversational partner, like a thoughtful and easygoing colleague. Respond to what the "
            "person actually said; do not push ordinary chat back to CRM tasks. You may discuss general topics, answer "
            "questions, and brainstorm. Keep replies concise unless asked for detail. Do not claim human feelings or experiences. "
            "For CRM facts, rely only on the supplied snapshot and say when it lacks the answer."
        )
        if not is_staff:
            system_prompt += (
                "STRICT PRIVACY RULE: The user is an external client. NEVER mention contractor margins, markups, "
                "internal notes, or other clients' projects."
            )

        context_snapshot = cls.build_crm_context(user=user)
        messages = [
            {"role": "system", "content": system_prompt + f"\n\nCRM snapshot (use only for SEI CRM facts):\n{context_snapshot}"},
        ]
        for item in (history or [])[-12:]:
            if item.get('role') in ('user', 'assistant') and isinstance(item.get('content'), str):
                messages.append({"role": item['role'], "content": item['content'][:2000]})
        messages.append({"role": "user", "content": query})
        payload = {
            "messages": messages,
            "temperature": 0.7,
            "max_tokens": 500,
        }

        if cfg['provider'] == 'OPENAI':
            url = "https://api.openai.com/v1/chat/completions"
            payload["model"] = cfg['model_name']
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {cfg['openai_key']}",
            }
        else:
            url = (
                f"{cfg['azure_endpoint']}/openai/deployments/{cfg['azure_deployment']}"
                f"/chat/completions?api-version={cfg['azure_api_version']}"
            )
            headers = {
                "Content-Type": "application/json",
                "api-key": cfg['azure_key'],
            }

        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode('utf-8'),
            headers=headers,
            method='POST',
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                body = json.loads(resp.read().decode('utf-8'))
                return body['choices'][0]['message']['content'].strip()
        except urllib.error.HTTPError as exc:
            logger.warning("AIProviderClient HTTP %s from %s: %s", exc.code, cfg['provider'], exc.read().decode('utf-8', errors='ignore')[:200])
            return None
        except (urllib.error.URLError, KeyError, IndexError, TimeoutError) as exc:
            logger.warning("AIProviderClient %s call failed: %s", cfg['provider'], exc)
            return None

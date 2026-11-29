import json
import os
import urllib.error
import urllib.parse
import urllib.request
from django.utils import timezone


class MicrosoftGraphClient:
    """
    Microsoft Graph OAuth 2.0 integration for SEI UK (Outlook Email & Calendar).
    Credentials are read from environment variables or SEISystemSettings (non-secret fields).
    """

    SCOPES = "offline_access User.Read Mail.Send Calendars.ReadWrite"

    @staticmethod
    def get_config(default_redirect_uri=""):
        from crm.models import SEISystemSettings
        settings_obj = SEISystemSettings.get_settings()

        tenant_id = (os.environ.get('MS_GRAPH_TENANT_ID') or settings_obj.ms_graph_tenant_id or 'common').strip()
        client_id = (os.environ.get('MS_GRAPH_CLIENT_ID') or settings_obj.ms_graph_client_id or '').strip()
        client_secret = os.environ.get('MS_GRAPH_CLIENT_SECRET', '').strip()
        redirect_uri = (
            os.environ.get('MS_GRAPH_REDIRECT_URI')
            or settings_obj.ms_graph_redirect_uri
            or default_redirect_uri
        ).strip()

        return {
            'tenant_id': tenant_id,
            'client_id': client_id,
            'client_secret': client_secret,
            'redirect_uri': redirect_uri,
            'has_credentials': bool(client_id and client_secret and tenant_id),
            'is_connected': settings_obj.ms_graph_connected,
            'connected_email': settings_obj.ms_graph_connected_email,
            'last_sync': settings_obj.ms_graph_last_sync,
        }

    @classmethod
    def build_authorize_url(cls, state, default_redirect_uri=""):
        cfg = cls.get_config(default_redirect_uri=default_redirect_uri)
        if not cfg['client_id']:
            return None
        params = urllib.parse.urlencode({
            'client_id': cfg['client_id'],
            'response_type': 'code',
            'redirect_uri': cfg['redirect_uri'],
            'response_mode': 'query',
            'scope': cls.SCOPES,
            'state': state,
        })
        return f"https://login.microsoftonline.com/{cfg['tenant_id']}/oauth2/v2.0/authorize?{params}"

    @classmethod
    def exchange_code_for_token(cls, code, session, default_redirect_uri=""):
        from crm.models import SEISystemSettings
        cfg = cls.get_config(default_redirect_uri=default_redirect_uri)
        if not cfg['has_credentials']:
            return False, "Microsoft Graph credentials (Client ID / Client Secret) are not configured."

        token_url = f"https://login.microsoftonline.com/{cfg['tenant_id']}/oauth2/v2.0/token"
        body = urllib.parse.urlencode({
            'client_id': cfg['client_id'],
            'client_secret': cfg['client_secret'],
            'code': code,
            'redirect_uri': cfg['redirect_uri'],
            'grant_type': 'authorization_code',
            'scope': cls.SCOPES,
        }).encode('utf-8')

        req = urllib.request.Request(
            token_url,
            data=body,
            headers={'Content-Type': 'application/x-www-form-urlencoded'},
            method='POST',
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                token_data = json.loads(resp.read().decode('utf-8'))
        except (urllib.error.URLError, urllib.error.HTTPError) as exc:
            return False, f"OAuth token exchange failed: {exc}"

        access_token = token_data.get('access_token')
        if not access_token:
            return False, "No access token returned by Microsoft Entra ID."

        session['ms_graph_access_token'] = access_token
        if token_data.get('refresh_token'):
            session['ms_graph_refresh_token'] = token_data['refresh_token']

        # Fetch signed-in user profile email
        connected_email = ""
        try:
            me_req = urllib.request.Request(
                "https://graph.microsoft.com/v1.0/me",
                headers={'Authorization': f"Bearer {access_token}"},
            )
            with urllib.request.urlopen(me_req, timeout=10) as me_resp:
                me_data = json.loads(me_resp.read().decode('utf-8'))
                connected_email = me_data.get('mail') or me_data.get('userPrincipalName') or ''
        except Exception:
            pass

        settings_obj = SEISystemSettings.get_settings()
        settings_obj.ms_graph_connected = True
        if connected_email:
            settings_obj.ms_graph_connected_email = connected_email
        settings_obj.ms_graph_last_sync = timezone.now()
        settings_obj.save()
        return True, f"Connected Microsoft 365 account ({connected_email or 'Verified'})."

    @staticmethod
    def disconnect(session):
        from crm.models import SEISystemSettings
        session.pop('ms_graph_access_token', None)
        session.pop('ms_graph_refresh_token', None)
        session.pop('ms_graph_oauth_state', None)
        settings_obj = SEISystemSettings.get_settings()
        settings_obj.ms_graph_connected = False
        settings_obj.ms_graph_connected_email = ""
        settings_obj.save()

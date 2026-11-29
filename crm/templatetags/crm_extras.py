import re
from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

register = template.Library()


@register.filter(name='render_markdown')
def render_markdown(value):
    """
    Safely renders lightweight markdown (### headings, **bold**, *italic*, `code`,
    and bullet lists) into styled HTML without raw '##' or '**' markers.
    """
    if not value:
        return ""

    text = escape(str(value)).replace('\r\n', '\n')
    lines = text.split('\n')
    html_parts = []
    in_list = False

    def inline_format(line_str):
        line_str = re.sub(
            r'`([^`]+)`',
            r'<code style="background:rgba(245,183,0,0.12); color:var(--sei-gold); padding:1px 6px; border-radius:4px; font-family:var(--font-mono); font-size:0.9em;">\1</code>',
            line_str,
        )
        line_str = re.sub(
            r'\*\*([^*]+)\*\*',
            r'<strong style="color:var(--text-primary); font-weight:700;">\1</strong>',
            line_str,
        )
        line_str = re.sub(r'\*([^*]+)\*', r'<em>\1</em>', line_str)
        return line_str

    for raw_line in lines:
        stripped = raw_line.strip()
        if not stripped:
            if in_list:
                html_parts.append('</ul>')
                in_list = False
            html_parts.append('<div style="height:8px;"></div>')
            continue

        if stripped.startswith('### '):
            if in_list:
                html_parts.append('</ul>')
                in_list = False
            heading = inline_format(stripped[4:])
            html_parts.append(
                f'<h4 style="color:var(--sei-gold); font-size:14.5px; font-weight:800; margin:10px 0 6px; letter-spacing:0.2px;">{heading}</h4>'
            )
        elif stripped.startswith('## '):
            if in_list:
                html_parts.append('</ul>')
                in_list = False
            heading = inline_format(stripped[3:])
            html_parts.append(
                f'<h3 style="color:var(--sei-gold); font-size:15.5px; font-weight:800; margin:12px 0 6px;">{heading}</h3>'
            )
        elif stripped.startswith('• ') or stripped.startswith('- ') or stripped.startswith('* '):
            if not in_list:
                html_parts.append('<ul style="margin:4px 0 8px 18px; padding:0; list-style:disc; color:var(--text-secondary);">')
                in_list = True
            item = inline_format(stripped[2:])
            html_parts.append(f'<li style="margin-bottom:4px; line-height:1.55;">{item}</li>')
        else:
            if in_list:
                html_parts.append('</ul>')
                in_list = False
            html_parts.append(f'<p style="margin:0 0 6px; line-height:1.6;">{inline_format(stripped)}</p>')

    if in_list:
        html_parts.append('</ul>')

    return mark_safe(''.join(html_parts))

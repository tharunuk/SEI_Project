/**
 * SEI CRM v2.0 - Client-Side Interactive Engine
 * Handles Kanban stage updates with Gate verification,
 * Toast notifications, dynamic form calculators & file dropzones.
 */

document.addEventListener('DOMContentLoaded', () => {
    initTabs();
    initKanbanInteractions();
    initNudgeToggles();
    initFormCalculators();
    initDropzones();
    initChevrons();
});

// Toast Engine
function showToast(message, type = 'info') {
    let container = document.getElementById('sei-toast-container');
    if (!container) {
        container = document.createElement('div');
        container.id = 'sei-toast-container';
        container.className = 'toast-container';
        document.body.appendChild(container);
    }

    const toast = document.createElement('div');
    toast.className = `toast-item toast-${type}`;
    
    let icon = `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="vertical-align:-2px;flex-shrink:0;"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>`;
    if (type === 'success') icon = '✓';
    if (type === 'error') icon = `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="vertical-align:-2px;flex-shrink:0;"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>`;

    toast.innerHTML = `
        <div style="display: flex; align-items: center; gap: 10px;">
            <span style="font-size: 16px;">${icon}</span>
            <span>${message}</span>
        </div>
        <button style="background: none; border: none; color: var(--text-muted); cursor: pointer; font-size: 16px;" onclick="this.parentElement.remove()">×</button>
    `;

    container.appendChild(toast);
    setTimeout(() => {
        if (toast.parentElement) toast.remove();
    }, 4500);
}

// Tab Switcher
function initTabs() {
    const tabBtns = document.querySelectorAll('.tab-btn');
    if (!tabBtns.length) return;

    tabBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            const targetId = btn.dataset.tab;
            
            document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
            document.querySelectorAll('.tab-pane').forEach(p => p.classList.remove('active'));

            btn.classList.add('active');
            const targetPane = document.getElementById(targetId);
            if (targetPane) targetPane.classList.add('active');
        });
    });
}

// Form Calculators: Dynamically calculate £ / Sq Ft
function initFormCalculators() {
    const sqftInput = document.getElementById('calc-sqft');
    const valueInput = document.getElementById('calc-value');
    const rateDisplay = document.getElementById('calc-rate-display');

    if (sqftInput && valueInput && rateDisplay) {
        const updateRate = () => {
            const sqft = parseFloat(sqftInput.value) || 0;
            const val = parseFloat(valueInput.value) || 0;
            if (sqft > 0 && val > 0) {
                const rate = val / sqft;
                rateDisplay.innerText = `£${rate.toFixed(1)} / sq ft`;
                
                // Color benchmark indicator
                if (rate < 80) {
                    rateDisplay.style.color = '#F59E0B'; // Low/Risk
                } else if (rate > 250) {
                    rateDisplay.style.color = '#3B82F6'; // Premium
                } else {
                    rateDisplay.style.color = '#10B981'; // Benchmark
                }
            } else {
                rateDisplay.innerText = '£0.0 / sq ft';
            }
        };

        sqftInput.addEventListener('input', updateRate);
        valueInput.addEventListener('input', updateRate);
        updateRate();
    }
}

// Drag & Drop File Upload Dropzone
function initDropzones() {
    const dropzones = document.querySelectorAll('.file-dropzone');
    dropzones.forEach(dz => {
        const fileInput = dz.querySelector('input[type="file"]');
        const filenameLabel = dz.querySelector('.dropzone-filename');

        dz.addEventListener('click', () => fileInput && fileInput.click());

        dz.addEventListener('dragover', (e) => {
            e.preventDefault();
            dz.classList.add('drag-active');
        });

        dz.addEventListener('dragleave', () => {
            dz.classList.remove('drag-active');
        });

        dz.addEventListener('drop', (e) => {
            e.preventDefault();
            dz.classList.remove('drag-active');
            if (e.dataTransfer.files.length && fileInput) {
                fileInput.files = e.dataTransfer.files;
                if (filenameLabel) {
                    filenameLabel.innerText = `Selected: ${fileInput.files[0].name}`;
                    showToast(`Loaded ${fileInput.files[0].name}`, 'success');
                }
            }
        });

        if (fileInput) {
            fileInput.addEventListener('change', () => {
                if (fileInput.files.length && filenameLabel) {
                    filenameLabel.innerText = `Selected: ${fileInput.files[0].name}`;
                    showToast(`Loaded ${fileInput.files[0].name}`, 'success');
                }
            });
        }
    });
}

// Stage Chevrons Click Navigation
function initChevrons() {
    const steps = document.querySelectorAll('.stage-step');
    steps.forEach(step => {
        step.addEventListener('click', () => {
            const oppId = step.dataset.oppId;
            const newStage = step.dataset.stage;
            if (oppId && newStage) {
                updateOpportunityStage(oppId, newStage);
            }
        });
    });
}

// Kanban Stage Updates with Quality Gate Enforcements
function initKanbanInteractions() {
    const oppCards = document.querySelectorAll('.opp-card[draggable="true"]');
    const cols = document.querySelectorAll('.pipeline-col');

    oppCards.forEach(card => {
        card.addEventListener('dragstart', (e) => {
            e.dataTransfer.setData('text/plain', card.dataset.oppId);
            card.classList.add('dragging');
        });

        card.addEventListener('dragend', () => {
            card.classList.remove('dragging');
        });
    });

    cols.forEach(col => {
        col.addEventListener('dragover', (e) => {
            e.preventDefault();
            col.classList.add('drag-hover');
        });

        col.addEventListener('dragleave', () => {
            col.classList.remove('drag-hover');
        });

        col.addEventListener('drop', (e) => {
            e.preventDefault();
            col.classList.remove('drag-hover');
            const oppId = e.dataTransfer.getData('text/plain');
            const newStage = col.dataset.stage;

            if (oppId && newStage) {
                updateOpportunityStage(oppId, newStage);
            }
        });
    });
}

function updateOpportunityStage(oppId, newStage) {
    const csrfToken = getCookie('csrftoken');
    const formData = new FormData();
    formData.append('new_stage', newStage);

    showToast('Validating pipeline quality gates...', 'info');

    fetch(`/api/opportunities/${oppId}/stage/`, {
        method: 'POST',
        headers: {
            'X-CSRFToken': csrfToken
        },
        body: formData
    })
    .then(async res => {
        const data = await res.json();
        if (res.ok && data.success) {
            showToast('Stage updated successfully!', 'success');
            setTimeout(() => window.location.reload(), 400);
        } else {
            showGateAlertModal(data.error || 'Stage update was blocked.');
            showToast(data.error || 'Quality Gate Enforced', 'error');
        }
    })
    .catch(err => {
        console.error('Error updating stage:', err);
        showToast('Network error while updating stage.', 'error');
    });
}

// Gate Alert Warning Modal
function showGateAlertModal(errorMessage) {
    let modal = document.getElementById('gate-alert-modal');
    if (!modal) {
        modal = document.createElement('div');
        modal.id = 'gate-alert-modal';
        modal.className = 'sei-modal active';
        modal.innerHTML = `
            <div class="modal-content" style="max-width: 520px; border-left: 5px solid var(--gate-block);">
                <div style="display: flex; align-items: center; gap: 12px; margin-bottom: 14px;">
                    <span style="font-size: 26px;"><svg width='15' height='15' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round' style='vertical-align:-2px;flex-shrink:0;'><path d='M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z'/></svg></span>
                    <div>
                        <h3 style="font-size: 16px; color: var(--gate-block); font-weight: 800; letter-spacing: 0.5px;">SEI QUALITY GATE ENFORCED</h3>
                        <p style="font-size: 11px; color: var(--text-muted); font-family: var(--font-mono);">South Eastern Interiors Operational Lock</p>
                    </div>
                </div>
                <div id="gate-alert-message" style="font-size: 13.5px; color: var(--text-primary); margin-bottom: 22px; line-height: 1.6; background: rgba(0,0,0,0.25); padding: 14px; border-radius: 8px; border: 1px solid var(--border-subtle);"></div>
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <a href="/admin/crm/seisystemsettings/1/change/" target="_blank" style="font-size: 11.5px; color: var(--sei-gold); text-decoration: none;">
                        <svg width='15' height='15' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round' style='vertical-align:-2px;flex-shrink:0;'><circle cx='12' cy='12' r='3'/><path d='M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4'/></svg> Adjust Gate Rules in Admin Settings ↗
                    </a>
                    <button class="btn btn-outline btn-sm" onclick="closeGateAlertModal()">Acknowledge & Inspect</button>
                </div>
            </div>
        `;
        document.body.appendChild(modal);
    }
    document.getElementById('gate-alert-message').innerText = errorMessage;
    modal.classList.add('active');
}

function closeGateAlertModal() {
    const modal = document.getElementById('gate-alert-modal');
    if (modal) modal.classList.remove('active');
}

// Sales Nudge Toggle
function initNudgeToggles() {
    document.querySelectorAll('.nudge-toggle-btn').forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.preventDefault();
            const nudgeId = btn.dataset.nudgeId;
            const csrfToken = getCookie('csrftoken');

            fetch(`/api/nudges/${nudgeId}/toggle/`, {
                method: 'POST',
                headers: { 'X-CSRFToken': csrfToken }
            })
            .then(res => res.json())
            .then(data => {
                if (data.success) {
                    const row = document.getElementById(`nudge-row-${nudgeId}`);
                    if (row) {
                        row.style.opacity = data.is_actioned ? '0.4' : '1.0';
                        btn.innerText = data.is_actioned ? 'Actioned ✓' : 'Mark Actioned';
                    }
                    showToast(data.is_actioned ? 'Nudge marked actioned.' : 'Nudge reopened.', 'success');
                }
            });
        });
    });
}

// Trigger AI Client Research
function runAIResearch(clientId) {
    const btn = document.getElementById('btn-run-ai-research');
    if (btn) {
        btn.innerText = 'Crawling & Synthesizing...';
        btn.disabled = true;
    }

    showToast('Running automated AI brand intelligence crawl...', 'info');

    const csrfToken = getCookie('csrftoken');
    fetch(`/api/clients/${clientId}/ai-research/`, {
        method: 'POST',
        headers: { 'X-CSRFToken': csrfToken }
    })
    .then(res => res.json())
    .then(data => {
        if (data.success) {
            showToast('AI Intelligence Profile generated!', 'success');
            setTimeout(() => window.location.reload(), 400);
        } else {
            showToast('AI Research error: ' + (data.error || 'Failed'), 'error');
            if (btn) {
                btn.innerText = 'Run AI Brand Intelligence';
                btn.disabled = false;
            }
        }
    })
    .catch(err => {
        showToast('Network error while running AI research.', 'error');
        if (btn) {
            btn.innerText = 'Run AI Brand Intelligence';
            btn.disabled = false;
        }
    });
}

// Helper: CSRF Cookie reader
function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}


// =====================================================================
// SEI AI ASSISTANT & PASSWORD TOGGLE INTERACTIONS
// =====================================================================

document.addEventListener('DOMContentLoaded', () => {
    initPasswordToggles();
});

function initPasswordToggles() {
    document.querySelectorAll('.password-toggle-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const input = btn.parentElement.querySelector('input');
            if (!input) return;
            if (input.type === 'password') {
                input.type = 'text';
                btn.innerHTML = `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="vertical-align:-2px;flex-shrink:0;"><path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94"/><line x1="1" y1="1" x2="23" y2="23"/></svg>`;
            } else {
                input.type = 'password';
                btn.innerHTML = `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="vertical-align:-2px;flex-shrink:0;"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>`;
            }
        });
    });
}

function toggleAIAssistant() {
    const drawer = document.getElementById('sei-assistant-drawer');
    const backdrop = document.getElementById('sei-assistant-backdrop');
    if (!drawer) return;

    const isOpen = drawer.classList.contains('open');
    if (isOpen) {
        drawer.classList.remove('open');
        if (backdrop) backdrop.classList.remove('open');
    } else {
        drawer.classList.add('open');
        if (backdrop) backdrop.classList.add('open');
        const input = document.getElementById('assistant-input');
        if (input) setTimeout(() => input.focus(), 300);
    }
}

function askAssistantPrompt(text) {
    const input = document.getElementById('assistant-input');
    if (input) {
        input.value = text;
        sendAssistantMessage();
    }
}

function sendAssistantMessage() {
    const input = document.getElementById('assistant-input');
    const body = document.getElementById('assistant-body');
    if (!input || !body) return;

    const query = input.value.trim();
    if (!query) return;

    // Append user message
    const userMsg = document.createElement('div');
    userMsg.className = 'assistant-msg user';
    userMsg.innerHTML = `
        <div class="assistant-avatar user-av"><svg width='15' height='15' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round' style='vertical-align:-2px;flex-shrink:0;'><path d='M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2'/><circle cx='12' cy='7' r='4'/></svg></div>
        <div class="assistant-bubble">${escapeHtml(query)}</div>
    `;
    body.appendChild(userMsg);
    input.value = '';
    body.scrollTop = body.scrollHeight;

    // Append loading bubble
    const loadingMsg = document.createElement('div');
    loadingMsg.className = 'assistant-msg bot';
    loadingMsg.id = 'assistant-loading-msg';
    loadingMsg.innerHTML = `
        <div class="assistant-avatar bot-av"><svg width='15' height='15' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round' style='vertical-align:-2px;flex-shrink:0;'><polygon points='13 2 3 14 12 14 11 22 21 10 12 10 13 2'/></svg></div>
        <div class="assistant-bubble" style="color: var(--text-muted); font-style: italic;">
            One moment, let me think...
        </div>
    `;
    body.appendChild(loadingMsg);
    body.scrollTop = body.scrollHeight;

    const csrfToken = getCookie('csrftoken') || document.querySelector('[name=csrfmiddlewaretoken]')?.value;

    fetch('/api/assistant/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/x-www-form-urlencoded',
            'X-CSRFToken': csrfToken
        },
        body: new URLSearchParams({ query: query })
    })
    .then(res => res.json())
    .then(data => {
        const loader = document.getElementById('assistant-loading-msg');
        if (loader) loader.remove();

        const botMsg = document.createElement('div');
        botMsg.className = 'assistant-msg bot';
        const formatted = formatSEIMarkdown(data.response || 'No response generated.');

        botMsg.innerHTML = `
            <div class="assistant-avatar bot-av"><svg width='15' height='15' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round' style='vertical-align:-2px;flex-shrink:0;'><polygon points='13 2 3 14 12 14 11 22 21 10 12 10 13 2'/></svg></div>
            <div class="assistant-bubble">${formatted}</div>
        `;
        body.appendChild(botMsg);
        body.scrollTop = body.scrollHeight;
    })
    .catch(err => {
        const loader = document.getElementById('assistant-loading-msg');
        if (loader) loader.remove();

        const errorMsg = document.createElement('div');
        errorMsg.className = 'assistant-msg bot';
        errorMsg.innerHTML = `
            <div class="assistant-avatar bot-av"><svg width='15' height='15' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round' style='vertical-align:-2px;flex-shrink:0;'><path d='M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z'/><line x1='12' y1='9' x2='12' y2='13'/><line x1='12' y1='17' x2='12.01' y2='17'/></svg></div>
            <div class="assistant-bubble" style="color: var(--gate-block);">
                Error communicating with the AI Assistant. Please verify your connection.
            </div>
        `;
        body.appendChild(errorMsg);
        body.scrollTop = body.scrollHeight;
    });
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.innerText = text;
    return div.innerHTML;
}

function formatSEIMarkdown(text) {
    const lines = escapeHtml(String(text || '')).replace(/\r\n/g, '\n').split('\n');
    const out = [];
    let inList = false;

    const inline = (s) => s
        .replace(/`([^`]+)`/g, '<code>$1</code>')
        .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
        .replace(/\*([^*]+)\*/g, '<em>$1</em>');

    for (const raw of lines) {
        const line = raw.trim();
        if (!line) {
            if (inList) { out.push('</ul>'); inList = false; }
            continue;
        }
        if (line.startsWith('### ')) {
            if (inList) { out.push('</ul>'); inList = false; }
            out.push(`<h4>${inline(line.slice(4))}</h4>`);
        } else if (line.startsWith('## ')) {
            if (inList) { out.push('</ul>'); inList = false; }
            out.push(`<h3>${inline(line.slice(3))}</h3>`);
        } else if (line.startsWith('- ') || line.startsWith('• ') || line.startsWith('* ')) {
            if (!inList) { out.push('<ul>'); inList = true; }
            out.push(`<li>${inline(line.slice(2))}</li>`);
        } else {
            if (inList) { out.push('</ul>'); inList = false; }
            out.push(`<p>${inline(line)}</p>`);
        }
    }
    if (inList) out.push('</ul>');
    return out.join('');
}


function fillTestAccount() {
    const userField = document.querySelector('input[name=username]');
    const passField = document.querySelector('input[name=password]');
    if (userField && passField) {
        userField.value = 'Test';
        passField.value = 'Test123';
        userField.focus();
    }
}


// =====================================================================
// ZOHO CRM INTERACTIONS: OMNI-SEARCH, QUICK-CREATE & ACTION CONFIRMATION
// =====================================================================

document.addEventListener('DOMContentLoaded', () => {
    initSidebarPersistence();
    initOmniSearch();
    initQuickCreate();
    initKeyboardShortcuts();
});

function initSidebarPersistence() {
    const nav = document.querySelector('.sei-nav');
    if (!nav) return;

    requestAnimationFrame(() => {
        const savedScroll = sessionStorage.getItem('sei_nav_scroll');
        if (savedScroll !== null) {
            nav.scrollTop = parseInt(savedScroll, 10) || 0;
        }
        const activeLink = nav.querySelector('a.active');
        if (activeLink) {
            activeLink.scrollIntoView({ block: 'nearest' });
        }
    });

    nav.addEventListener('click', (e) => {
        if (e.target.closest('a')) {
            sessionStorage.setItem('sei_nav_scroll', String(nav.scrollTop));
        }
    });
    nav.addEventListener('scroll', () => {
        sessionStorage.setItem('sei_nav_scroll', String(nav.scrollTop));
    });
}

function initKeyboardShortcuts() {
    document.addEventListener('keydown', (e) => {
        // Press '/' to focus omni-search when not inside an input/textarea
        if (e.key === '/' && !['INPUT', 'TEXTAREA'].includes(document.activeElement.tagName)) {
            e.preventDefault();
            const searchInput = document.getElementById('global-omni-search');
            if (searchInput) {
                searchInput.focus();
                searchInput.select();
            }
        }
        // Press 'Escape' to close dropdowns / modals / AI drawer
        if (e.key === 'Escape') {
            closeAllDropdowns();
        }
    });
}

function initQuickCreate() {
    document.addEventListener('click', (e) => {
        const menu = document.getElementById('quick-create-menu');
        if (menu && !e.target.closest('#quick-create-menu') && !e.target.closest('button[onclick*="toggleQuickCreateMenu"]')) {
            menu.style.display = 'none';
        }
    });
}

function toggleQuickCreateMenu() {
    const menu = document.getElementById('quick-create-menu');
    if (!menu) return;
    menu.style.display = menu.style.display === 'none' ? 'block' : 'none';
}

function initOmniSearch() {
    const input = document.getElementById('global-omni-search');
    const dropdown = document.getElementById('omni-search-results');
    if (!input || !dropdown) return;

    let debounceTimer = null;

    input.addEventListener('input', () => {
        clearTimeout(debounceTimer);
        const query = input.value.trim();
        if (query.length < 2) {
            dropdown.style.display = 'none';
            return;
        }

        debounceTimer = setTimeout(() => {
            fetch(`/api/search/?q=${encodeURIComponent(query)}`)
                .then(res => res.json())
                .then(data => {
                    if (data.results && data.results.length > 0) {
                        dropdown.innerHTML = data.results.map(item => `
                            <a href="${item.url}" class="omni-result-item">
                                <div>
                                    <div class="omni-result-title">${escapeHtml(item.title)}</div>
                                    <div class="omni-result-meta">${escapeHtml(item.subtitle)}</div>
                                </div>
                                <span class="nav-badge">${escapeHtml(item.type)}</span>
                            </a>
                        `).join('');
                        dropdown.style.display = 'block';
                    } else {
                        dropdown.innerHTML = `<div style="padding: 14px; text-align: center; color: var(--text-muted); font-size: 12.5px;">No matching records found for "${escapeHtml(query)}"</div>`;
                        dropdown.style.display = 'block';
                    }
                })
                .catch(() => {
                    dropdown.style.display = 'none';
                });
        }, 250);
    });

    document.addEventListener('click', (e) => {
        if (!e.target.closest('.topbar-search-wrap')) {
            dropdown.style.display = 'none';
        }
    });
}

function closeAllDropdowns() {
    const omni = document.getElementById('omni-search-results');
    if (omni) omni.style.display = 'none';
    const qc = document.getElementById('quick-create-menu');
    if (qc) qc.style.display = 'none';
    closeActionModal();
}

function openActionModal(diffText, onConfirm) {
    const modal = document.getElementById('ai-action-modal');
    const diffContainer = document.getElementById('ai-action-diff');
    const confirmBtn = document.getElementById('ai-confirm-btn');
    if (!modal || !diffContainer || !confirmBtn) return;

    diffContainer.innerText = diffText;
    confirmBtn.onclick = () => {
        modal.style.display = 'none';
        if (typeof onConfirm === 'function') onConfirm();
    };
    modal.style.display = 'flex';
}

function closeActionModal() {
    const modal = document.getElementById('ai-action-modal');
    if (modal) modal.style.display = 'none';
}

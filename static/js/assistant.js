(function () {
    function getCsrfToken() {
        const cookieValue = document.cookie
            .split('; ')
            .find((row) => row.startsWith('csrftoken='));
        if (cookieValue) return decodeURIComponent(cookieValue.split('=')[1]);
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute('content') : '';
    }

    function escapeHtml(str) {
        const div = document.createElement('div');
        div.textContent = str == null ? '' : String(str);
        return div.innerHTML;
    }

    function renderActionCard(act, messageId, idx, currencySymbol) {
        const sym = currencySymbol || window.MM_CURRENCY_SYMBOL || '₹';
        const undoneClass = act.status === 'undone' ? ' undone' : '';
        let title = 'Updated';
        let details = '';

        if (act.type === 'expense') {
            title = `Added Expense • ${sym}${Number(act.amount).toLocaleString()}`;
            details = `${escapeHtml(act.description)} • Category: <strong>${escapeHtml(act.category)}</strong> • ${escapeHtml(act.date)}`;
            if (act.limit_warning) {
                details += `<div class="mt-1" style="color:#c9544d;font-weight:600;">Daily limit (${sym}${act.daily_limit}) exceeded today (${sym}${act.today_total})</div>`;
            }
        } else if (act.type === 'income') {
            title = `Added Income • ${sym}${Number(act.amount).toLocaleString()}`;
            details = `${escapeHtml(act.description)} • Source: <strong>${escapeHtml(act.source)}</strong> • ${escapeHtml(act.date)}`;
        } else if (act.type === 'goal') {
            title = `Created Goal • ${escapeHtml(act.name)}`;
            details = `Target: <strong>${sym}${Number(act.amount_to_save).toLocaleString()}</strong> by ${escapeHtml(act.end_date)} (${sym}${act.daily_savings_required}/day)`;
        } else if (act.type === 'goal_contribution') {
            title = `Goal Updated • ${escapeHtml(act.name)}`;
            details = `Added ${sym}${Number(act.added_amount).toLocaleString()} • ${act.saved_percentage}% complete`;
        } else if (act.type === 'limit') {
            title = `Daily Limit Updated • ${sym}${Number(act.daily_limit).toLocaleString()}`;
            details = `New daily spending threshold saved.`;
        }

        const canUndo = ['expense', 'income', 'goal', 'goal_contribution'].includes(act.type) && act.status !== 'undone';
        const undoBtn = canUndo
            ? `<button type="button" class="mm-undo-btn" data-msg-id="${messageId}" data-idx="${idx}" style="border:none;background:#fff;color:#c9544d;border-radius:8px;padding:3px 9px;font-size:11px;font-weight:600;cursor:pointer;">Undo</button>`
            : (act.status === 'undone' ? `<span style="font-size:11px;color:#848885;">Undone</span>` : '');

        return `
            <div class="mm-action-card${undoneClass}">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:4px;">
                    <strong style="color:#2d4a3c;">${title}</strong>
                    ${undoBtn}
                </div>
                <div>${details}</div>
            </div>
        `;
    }

    window.initMoneyMentorAssistant = function (config) {
        const chatBox = document.querySelector(config.chatBoxSelector);
        const inputEl = document.querySelector(config.inputSelector);
        const sendBtn = document.querySelector(config.sendBtnSelector);
        const micBtn = document.querySelector(config.micBtnSelector);
        const statusEl = document.querySelector(config.statusSelector);
        const ttsToggle = config.ttsToggleSelector ? document.querySelector(config.ttsToggleSelector) : null;
        const langSelect = config.langSelectSelector ? document.querySelector(config.langSelectSelector) : null;
        const suggestionsContainer = config.suggestionsSelector ? document.querySelector(config.suggestionsSelector) : null;

        if (!chatBox || !inputEl || !sendBtn) return;

        let lastMode = 'text';
        let recognition = null;
        let isListening = false;

        function scrollToBottom() {
            chatBox.scrollTop = chatBox.scrollHeight;
        }
        scrollToBottom();

        function setStatus(text, isError) {
            if (!statusEl) return;
            statusEl.textContent = text || '';
            statusEl.style.color = isError ? '#c9544d' : '#4f7261';
        }

        function speakText(text) {
            if (!ttsToggle || !ttsToggle.checked || !('speechSynthesis' in window)) return;
            try {
                window.speechSynthesis.cancel();
                const utter = new SpeechSynthesisUtterance(text);
                utter.lang = (langSelect && langSelect.value) || 'en-US';
                utter.rate = 1.02;
                window.speechSynthesis.speak(utter);
            } catch (e) {}
        }

        function appendMessage(role, content, actions, messageId) {
            const msgDiv = document.createElement('div');
            msgDiv.className = `mm-msg ${role}`;
            let html = `<div>${escapeHtml(content)}</div>`;
            if (actions && actions.length) {
                actions.forEach((act, idx) => {
                    html += renderActionCard(act, messageId, idx);
                });
            }
            msgDiv.innerHTML = html;
            chatBox.appendChild(msgDiv);
            scrollToBottom();
        }

        function updateInsightsPanel(insights) {
            if (!suggestionsContainer || !insights || !insights.suggestions) return;
            suggestionsContainer.innerHTML = insights.suggestions.map((s) => {
                const badgeClass = s.tone === 'danger' ? 'mm-pill-neg' : (s.tone === 'sage' ? 'mm-pill-pos' : 'mm-pill-neutral');
                return `
                    <div class="mm-subcard" style="margin-bottom:10px;">
                        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:4px;">
                            <strong style="font-size:13px;">${escapeHtml(s.title)}</strong>
                            <span class="${badgeClass}">${escapeHtml(s.tag)}</span>
                        </div>
                        <p style="margin:0;font-size:12.5px;color:#686c69;line-height:1.45;">${escapeHtml(s.detail)}</p>
                    </div>
                `;
            }).join('');
        }

        async function sendMessage(overrideText, modeOverride) {
            const msg = (overrideText !== undefined ? overrideText : inputEl.value).trim();
            if (!msg) return;

            const mode = modeOverride || lastMode || 'text';
            lastMode = 'text';
            inputEl.value = '';
            appendMessage('user', msg, [], null);
            setStatus('Thinking & checking your finances...');
            sendBtn.disabled = true;

            try {
                const res = await fetch('/assistant/chat/', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRFToken': getCsrfToken(),
                    },
                    body: JSON.stringify({ message: msg, mode }),
                });
                const data = await res.json();
                if (!res.ok) {
                    appendMessage('assistant', data.error || 'Sorry, something went wrong.', [], null);
                    setStatus('', false);
                } else {
                    appendMessage('assistant', data.reply, data.actions || [], data.message_id);
                    updateInsightsPanel(data.insights);
                    setStatus(data.actions && data.actions.length ? 'Details saved automatically!' : '', false);
                    speakText(data.reply);
                }
            } catch (err) {
                appendMessage('assistant', 'Network error contacting MoneyMentor AI.', [], null);
                setStatus('Connection error', true);
            } finally {
                sendBtn.disabled = false;
            }
        }

        sendBtn.addEventListener('click', () => sendMessage());
        inputEl.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                sendMessage();
            }
        });

        // Quick prompt chips
        document.querySelectorAll(config.chipSelector || '.mm-prompt-chip').forEach((btn) => {
            btn.addEventListener('click', () => {
                const promptText = btn.getAttribute('data-prompt') || btn.textContent.trim();
                sendMessage(promptText, 'text');
            });
        });

        // Undo button delegation
        chatBox.addEventListener('click', async (e) => {
            const btn = e.target.closest('.mm-undo-btn');
            if (!btn) return;
            const messageId = btn.getAttribute('data-msg-id');
            const idx = Number(btn.getAttribute('data-idx'));
            btn.disabled = true;
            btn.textContent = '...';
            try {
                const res = await fetch('/assistant/undo/', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRFToken': getCsrfToken(),
                    },
                    body: JSON.stringify({ message_id: messageId, action_index: idx }),
                });
                const data = await res.json();
                if (res.ok && data.status === 'undone') {
                    const card = btn.closest('.mm-action-card');
                    if (card) card.classList.add('undone');
                    btn.outerHTML = '<span style="font-size:11px;color:#848885;">Undone</span>';
                    updateInsightsPanel(data.insights);
                    setStatus('Entry removed.', false);
                }
            } catch (err) {
                btn.disabled = false;
                btn.textContent = 'Undo';
            }
        });

        // Clear chat button
        if (config.clearBtnSelector) {
            const clearBtn = document.querySelector(config.clearBtnSelector);
            if (clearBtn) {
                clearBtn.addEventListener('click', async () => {
                    const res = await fetch('/assistant/clear/', {
                        method: 'POST',
                        headers: { 'X-CSRFToken': getCsrfToken() },
                    });
                    if (res.ok) {
                        chatBox.innerHTML = '';
                        appendMessage('assistant', 'Chat cleared. Type or tap the microphone to log expenses, income, goals, or ask for suggestions!', [], null);
                    }
                });
            }
        }

        // Microphone (Web Speech API)
        if (micBtn) {
            const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
            if (!SpeechRecognition) {
                micBtn.title = 'Voice input requires Chrome, Edge, or Safari with SpeechRecognition';
                micBtn.addEventListener('click', () => {
                    setStatus('Browser voice recognition is not supported here. Try Chrome or Edge, or type your request.', true);
                });
            } else {
                recognition = new SpeechRecognition();
                recognition.continuous = false;
                recognition.interimResults = true;

                recognition.onstart = () => {
                    isListening = true;
                    micBtn.classList.add('listening');
                    setStatus('Listening... speak now (e.g., "Spent 250 on lunch today")', false);
                };

                recognition.onresult = (event) => {
                    let interimTranscript = '';
                    let finalTranscript = '';
                    for (let i = event.resultIndex; i < event.results.length; i++) {
                        const transcript = event.results[i][0].transcript;
                        if (event.results[i].isFinal) {
                            finalTranscript += transcript;
                        } else {
                            interimTranscript += transcript;
                        }
                    }
                    inputEl.value = (finalTranscript || interimTranscript).trim();
                    if (finalTranscript.trim()) {
                        lastMode = 'voice';
                        setTimeout(() => sendMessage(finalTranscript.trim(), 'voice'), 250);
                    }
                };

                recognition.onerror = (event) => {
                    isListening = false;
                    micBtn.classList.remove('listening');
                    if (event.error === 'not-allowed') {
                        setStatus('Microphone permission denied. Please allow mic access in your browser.', true);
                    } else if (event.error === 'no-speech') {
                        setStatus('No speech detected. Tap the mic and try again.', true);
                    } else {
                        setStatus(`Voice error: ${event.error}`, true);
                    }
                };

                recognition.onend = () => {
                    isListening = false;
                    micBtn.classList.remove('listening');
                };

                micBtn.addEventListener('click', () => {
                    if (isListening) {
                        recognition.stop();
                    } else {
                        recognition.lang = (langSelect && langSelect.value) || 'en-IN';
                        try {
                            recognition.start();
                        } catch (e) {
                            recognition.stop();
                        }
                    }
                });
            }
        }
    };
})();

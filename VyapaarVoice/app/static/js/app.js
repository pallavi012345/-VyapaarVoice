/**
 * VyapaarVoice — Main Prototype UI & Voice Interaction Controller (Phase 4.1)
 * Supports: Kannada (kn-IN), Kanglish (en-IN fallback + Kanglish NLP), Indian English (en-IN), Hindi (hi-IN)
 * Features:
 * - Robust Speech Recognition lifecycle with fallback transcript preservation
 * - Permission checking and device availability diagnostics
 * - 2-step financial confirmation & voice confirmation
 * - Immediate SQLite persistent storage
 * - Customer Khata balance updates
 * - Duplicate submission prevention
 * - Filterable transaction ledger
 */

document.addEventListener('DOMContentLoaded', () => {
    // Current Application State
    let currentState = 'READY'; // READY, LISTENING, TRANSCRIBING, UNDERSTANDING, CONFIRMATION, SAVED, ERROR
    let selectedLang = 'kanglish';
    let currentSttLang = 'en-IN'; // Practical STT fallback for Kanglish
    let currentParsedData = null; // Stored parsed transaction awaiting confirmation
    let isSaving = false; // Prevents duplicate double-click saves
    let allTransactions = []; // Cached transactions for client-side filtering
    let activeFilter = 'ALL'; // ALL, SALE, EXPENSE, CREDIT_GIVEN, CREDIT_REPAID

    // DOM Elements
    const statePill = document.getElementById('statePill');
    const stateName = document.getElementById('stateName');
    const stateHint = document.getElementById('stateHint');
    const mainMicBtn = document.getElementById('mainMicBtn');
    const heroCard = document.querySelector('.voice-hero-card');
    const micPrimaryLabel = document.getElementById('micPrimaryLabel');
    const micSecondaryLabel = document.getElementById('micSecondaryLabel');
    const transcriptText = document.getElementById('transcriptText');
    const detectedLangBadge = document.getElementById('detectedLangBadge');
    const manualTextInput = document.getElementById('manualTextInput');
    const sendManualBtn = document.getElementById('sendManualBtn');
    const demoChips = document.querySelectorAll('.demo-chip');

    // Modals
    const confirmModalOverlay = document.getElementById('confirmModalOverlay');
    const closeModalBtn = document.getElementById('closeModalBtn');
    const btnCancelTx = document.getElementById('btnCancelTx');
    const btnEditTx = document.getElementById('btnEditTx');
    const btnConfirmTx = document.getElementById('btnConfirmTx');
    const editInputsCard = document.getElementById('editInputsCard');
    const editAmountInput = document.getElementById('editAmountInput');
    const editCustomerInput = document.getElementById('editCustomerInput');

    const clarifyModalOverlay = document.getElementById('clarifyModalOverlay');
    const closeClarifyBtn = document.getElementById('closeClarifyBtn');
    const btnClarifyRetry = document.getElementById('btnClarifyRetry');
    const clarifyMessageText = document.getElementById('clarifyMessageText');
    const clarifySpeechText = document.getElementById('clarifySpeechText');

    // Confirmation Preview Fields
    const previewTxType = document.getElementById('previewTxType');
    const previewAmount = document.getElementById('previewAmount');
    const previewCustomerRow = document.getElementById('previewCustomerRow');
    const previewCustomer = document.getElementById('previewCustomer');
    const previewDescription = document.getElementById('previewDescription');
    const previewDate = document.getElementById('previewDate');
    const previewSpeech = document.getElementById('previewSpeech');
    const voiceFeedbackText = document.getElementById('voiceFeedbackText');

    // Dashboard Metric Fields
    const valTodaySales = document.getElementById('valTodaySales');
    const valTodayExpenses = document.getElementById('valTodayExpenses');
    const valOutstandingCredit = document.getElementById('valOutstandingCredit');
    const valTxCount = document.getElementById('valTxCount');
    const txTableBody = document.getElementById('txTableBody');
    const refreshTxBtn = document.getElementById('refreshTxBtn');
    const greetingTime = document.getElementById('greetingTime');
    const filterButtons = document.querySelectorAll('.tx-filter-btn');

    // -------------------------------------------------------------
    // 0. Toast Notification Helper
    // -------------------------------------------------------------
    function showToast(message, isError = false) {
        const existing = document.querySelector('.toast-msg');
        if (existing) existing.remove();

        const toast = document.createElement('div');
        toast.className = `toast-msg ${isError ? 'toast-error' : ''}`;
        toast.innerHTML = `<span>${isError ? '⚠️' : '✓'}</span><span>${message}</span>`;
        document.body.appendChild(toast);

        setTimeout(() => {
            toast.style.opacity = '0';
            setTimeout(() => toast.remove(), 400);
        }, 4000);
    }

    // -------------------------------------------------------------
    // 1. Time-Based Greeting
    // -------------------------------------------------------------
    function updateGreeting() {
        const hour = new Date().getHours();
        if (hour < 12) {
            greetingTime.innerText = "Shubhodaya 🙏 • Good Morning";
        } else if (hour < 17) {
            greetingTime.innerText = "Namaskara 🙏 • Good Afternoon";
        } else {
            greetingTime.innerText = "Shubhasanje 🙏 • Good Evening";
        }
    }
    updateGreeting();

    // -------------------------------------------------------------
    // 2. Language Switcher
    // -------------------------------------------------------------
    const langPills = document.querySelectorAll('.lang-pill');
    langPills.forEach(pill => {
        pill.addEventListener('click', () => {
            langPills.forEach(p => p.classList.remove('active'));
            pill.classList.add('active');
            selectedLang = pill.getAttribute('data-lang');
            currentSttLang = pill.getAttribute('data-stt');
            const pillNative = pill.querySelector('.pill-native').innerText;
            detectedLangBadge.innerText = `Mode: ${pillNative} (${currentSttLang})`;
            showToast(`Speech language set to ${pillNative} (${currentSttLang})`, false);
        });
    });

    // -------------------------------------------------------------
    // 3. Application State Machine
    // -------------------------------------------------------------
    function setAppState(state, customHint) {
        currentState = state;
        stateName.innerText = state;
        statePill.className = 'state-pill';

        // Clear listening class on hero card
        heroCard.classList.remove('listening');

        switch (state) {
            case 'READY':
                statePill.classList.add('state-ready');
                stateHint.innerText = customHint || 'Press microphone to begin speaking';
                micPrimaryLabel.innerText = 'TAP AND SPEAK';
                micSecondaryLabel.innerText = 'ಮಾತನಾಡಿ • Click once to record sentence';
                break;

            case 'LISTENING':
                statePill.classList.add('state-listening');
                heroCard.classList.add('listening');
                stateHint.innerText = 'Listening to speech... Speak clearly now';
                micPrimaryLabel.innerText = 'LISTENING...';
                micSecondaryLabel.innerText = 'Speak your transaction now (e.g., 500 sale aaytu)';
                break;

            case 'TRANSCRIBING':
                statePill.classList.add('state-transcribing');
                stateHint.innerText = 'Capturing spoken words...';
                micPrimaryLabel.innerText = 'TRANSCRIBING...';
                micSecondaryLabel.innerText = 'Converting voice to text...';
                break;

            case 'UNDERSTANDING':
                statePill.classList.add('state-understanding');
                stateHint.innerText = 'VyapaarVoice NLP engine is analyzing intent & amount...';
                micPrimaryLabel.innerText = 'UNDERSTANDING...';
                micSecondaryLabel.innerText = 'Normalizing Kanglish & extracting entities...';
                break;

            case 'CONFIRMATION':
                statePill.classList.add('state-confirmation');
                stateHint.innerText = 'Transaction understood. Please confirm below.';
                micPrimaryLabel.innerText = 'CONFIRM TRANSACTION';
                micSecondaryLabel.innerText = 'Review details before saving to Khata';
                break;

            case 'SAVED':
                statePill.classList.add('state-saved');
                stateHint.innerText = customHint || 'Transaction saved successfully to database!';
                micPrimaryLabel.innerText = 'SAVED ✓';
                micSecondaryLabel.innerText = 'Recorded in SQLite ledger';
                setTimeout(() => setAppState('READY'), 3000);
                break;

            case 'ERROR':
                statePill.classList.add('state-error');
                stateHint.innerText = customHint || 'Speech not recognized. Please tap and try again.';
                micPrimaryLabel.innerText = 'TRY AGAIN';
                micSecondaryLabel.innerText = 'Tap mic or type manually below';
                break;
        }
    }

    // -------------------------------------------------------------
    // 4. Web Speech Recognition (Browser STT) & Hardware Probing
    // -------------------------------------------------------------
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    let recognition = null;
    let finalTranscriptReceived = '';
    let latestInterimTranscript = '';
    let speechErrorOccurred = false;

    // Probe microphone permission explicitly
    async function ensureMicrophonePermission() {
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            return true; // Browser doesn't support getUserMedia, let SpeechRecognition prompt directly
        }

        try {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            // Release the audio stream immediately so it doesn't lock the microphone device
            stream.getTracks().forEach(track => track.stop());
            return true;
        } catch (err) {
            console.warn('Microphone permission check failed:', err);
            let userPrompt = 'Microphone access is unavailable.';
            if (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError') {
                userPrompt = 'Microphone permission denied. Please allow microphone in your browser settings (click lock icon in address bar) or type in the box below.';
            } else if (err.name === 'NotFoundError' || err.name === 'DevicesNotFoundError') {
                userPrompt = 'No microphone device found on your computer. Please connect a mic or use the text box below.';
            }
            setAppState('ERROR', userPrompt);
            showToast(userPrompt, true);
            transcriptText.innerText = `"${userPrompt}"`;
            transcriptText.style.color = '#fb7185';
            return false;
        }
    }

    if (SpeechRecognition) {
        recognition = new SpeechRecognition();
        recognition.continuous = false; // Capture once then auto-stop
        recognition.interimResults = true; // Show live interim preview
        recognition.maxAlternatives = 1;

        recognition.onstart = () => {
            finalTranscriptReceived = '';
            latestInterimTranscript = '';
            speechErrorOccurred = false;
            setAppState('LISTENING');
            transcriptText.innerText = 'Listening... (Speak your transaction now)';
            transcriptText.style.color = '#38bdf8';
        };

        recognition.onresult = (event) => {
            speechErrorOccurred = false;
            let finalAccum = '';
            let interimAccum = '';

            for (let i = 0; i < event.results.length; ++i) {
                const res = event.results[i];
                if (res.isFinal) {
                    finalAccum += res[0].transcript;
                } else {
                    interimAccum += res[0].transcript;
                }
            }

            if (finalAccum) finalTranscriptReceived = finalAccum;
            latestInterimTranscript = interimAccum;

            const currentDisplay = (finalTranscriptReceived || latestInterimTranscript).trim();
            if (currentDisplay) {
                transcriptText.innerText = `"${currentDisplay}"`;
                transcriptText.style.color = '#ffffff';
            }
        };

        recognition.onspeechend = () => {
            // Speech ended naturally: show transcribing status but DO NOT forcefully abort
            setAppState('TRANSCRIBING');
        };

        recognition.onend = () => {
            if (speechErrorOccurred) {
                speechErrorOccurred = false;
                return;
            }

            // Fallback: if isFinal was never set before speech ended, use the interim transcript
            const spokenText = (finalTranscriptReceived || latestInterimTranscript).trim();

            // Check if confirmation modal is active -> Handle voice confirmation command
            if (currentState === 'CONFIRMATION' && confirmModalOverlay.classList.contains('active')) {
                if (spokenText) handleVoiceConfirmationCommand(spokenText);
                return;
            }

            if (spokenText) {
                processVoiceTranscript(spokenText);
            } else {
                const msg = 'No speech detected. Please speak closer to your microphone or type below.';
                setAppState('ERROR', msg);
                transcriptText.innerText = `"${msg}"`;
                transcriptText.style.color = '#fb7185';
            }
        };

        recognition.onerror = (event) => {
            console.warn('Speech recognition error event:', event.error);
            speechErrorOccurred = true;

            if (event.error === 'aborted') {
                setAppState('READY', 'Listening cancelled.');
                return;
            }

            let errMsg = 'Microphone error: ' + event.error;
            if (event.error === 'not-allowed') {
                errMsg = 'Microphone permission denied. Please allow microphone access in your browser or type below.';
            } else if (event.error === 'no-speech') {
                errMsg = 'No speech heard. Please speak closer to your mic or tap a demo chip.';
            } else if (event.error === 'network') {
                errMsg = 'Speech network error (STT requires internet in Chrome). Please use manual text input.';
            } else if (event.error === 'audio-capture') {
                errMsg = 'No microphone device found. Please connect a mic or use manual text input.';
            }

            setAppState('ERROR', errMsg);
            transcriptText.innerText = `"${errMsg}"`;
            transcriptText.style.color = '#fb7185';
            showToast(errMsg, true);
        };
    } else {
        console.warn('Web Speech API is not supported in this browser.');
        detectedLangBadge.innerText = 'Speech STT not supported in browser';
        detectedLangBadge.style.color = '#fb7185';
    }

    // Mic Button Click Handler
    mainMicBtn.addEventListener('click', async () => {
        if (!recognition) {
            const unsupp = 'Speech Recognition is not supported by your browser. Please use Chrome or Edge, or use the manual text box below.';
            alert(unsupp);
            showToast(unsupp, true);
            return;
        }

        if (currentState === 'LISTENING') {
            try { recognition.stop(); } catch (e) {}
            return;
        }

        // Verify mic permissions first
        const hasPerm = await ensureMicrophonePermission();
        if (!hasPerm) return;

        try {
            // Cancel any ongoing speech synthesis feedback so it doesn't feed back into mic
            if ('speechSynthesis' in window) window.speechSynthesis.cancel();

            recognition.lang = currentSttLang;
            recognition.start();
        } catch (err) {
            console.warn('Recognition start exception, retrying:', err);
            try {
                recognition.stop();
                setTimeout(() => {
                    recognition.lang = currentSttLang;
                    recognition.start();
                }, 200);
            } catch (retryErr) {
                console.error('Recognition retry failed:', retryErr);
            }
        }
    });

    // Voice Confirmation Voice Commands handler
    function handleVoiceConfirmationCommand(speech) {
        const s = speech.toLowerCase().trim();
        const confirmPhrases = ['confirm', 'save', 'sari', 'aaytu', 'aaythu', 'yes', 'haan', 'ok', 'ಮಾಡೋಣ', 'ಸರಿ'];
        const cancelPhrases = ['cancel', 'beda', 'stop', 'no', 'nahi', 'ಬೇಡ'];

        for (const p of confirmPhrases) {
            if (s.includes(p)) {
                confirmTransactionAction();
                return;
            }
        }

        for (const p of cancelPhrases) {
            if (s.includes(p)) {
                closeAllModals();
                return;
            }
        }
    }

    // -------------------------------------------------------------
    // 5. Speech Synthesis (Audio Confirmation Read-back)
    // -------------------------------------------------------------
    function speakAudioFeedback(textToSpeak) {
        if (!('speechSynthesis' in window)) return;

        window.speechSynthesis.cancel(); // Cancel any ongoing audio
        const utterance = new SpeechSynthesisUtterance(textToSpeak);
        utterance.rate = 0.95;
        utterance.pitch = 1.0;

        // Try to pick language-matched voice if available
        const voices = window.speechSynthesis.getVoices();
        if (selectedLang === 'kn') {
            const knVoice = voices.find(v => v.lang.includes('kn'));
            if (knVoice) utterance.voice = knVoice;
        } else if (selectedLang === 'hi') {
            const hiVoice = voices.find(v => v.lang.includes('hi'));
            if (hiVoice) utterance.voice = hiVoice;
        } else {
            const enVoice = voices.find(v => v.lang.includes('en-IN') || v.lang.includes('en'));
            if (enVoice) utterance.voice = enVoice;
        }

        window.speechSynthesis.speak(utterance);
    }

    // -------------------------------------------------------------
    // 6. Process Voice Transcript via Backend NLP API
    // -------------------------------------------------------------
    async function processVoiceTranscript(transcript) {
        setAppState('UNDERSTANDING');
        transcriptText.innerText = `"${transcript}"`;
        transcriptText.style.color = '#ffffff';

        try {
            const currentLang = languageSelect ? languageSelect.value : 'kn-IN';
            const response = await fetch('/api/parse-speech', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ transcript, language: currentLang })
            });

            const data = await response.json();

            if (!data.success || !data.data) {
                setAppState('ERROR', data.error || 'Failed to process speech');
                showToast(data.error || 'Failed to process speech', true);
                return;
            }

            // Case BI: Business Intelligence Query (Phase 7)
            if (data.is_business_query) {
                showBusinessIntelligenceResult(data.data);
                setAppState('READY', data.data.display_text || 'Query answered');
                return;
            }

            const parsed = data.data;
            detectedLangBadge.innerText = `Detected: ${(parsed.language_detected || 'kn').toUpperCase()}`;

            // Case A: Clarification Needed (Missing amount, missing customer for credit, ambiguous amounts)
            if (parsed.needs_clarification || !parsed.is_valid) {
                showClarificationModal(parsed.clarification_reason, transcript);
                setAppState('READY', parsed.clarification_reason);
                return;
            }

            // Case B: Valid Transaction -> Open Confirmation Preview
            currentParsedData = parsed;
            showConfirmationModal(parsed);

        } catch (err) {
            console.error('API Error during speech processing:', err);
            setAppState('ERROR', 'Network or backend error. Please check server.');
            showToast('Network error during speech processing', true);
        }
    }

    // -------------------------------------------------------------
    // 6.1 Voice Business Intelligence Display (Phase 7)
    // -------------------------------------------------------------
    function showBusinessIntelligenceResult(biData) {
        const biCard = document.getElementById('biResultCard');
        if (!biCard) return;

        const badge = document.getElementById('biQueryTypeBadge');
        const title = document.getElementById('biMetricTitle');
        const spoken = document.getElementById('biSpokenText');
        const highlight = document.getElementById('biStatHighlight');
        const detailsContainer = document.getElementById('biDetailsContainer');

        if (badge) badge.innerText = (biData.query_type || 'BI QUERY').replace(/_/g, ' ');
        if (title) title.innerText = biData.metric || "Business Query";
        if (spoken) spoken.innerText = `"${biData.spoken_answer || ''}"`;
        if (highlight) highlight.innerText = biData.display_text || '';

        // If customers list returned, show rich chips
        if (detailsContainer) {
            if (biData.customers && Array.isArray(biData.customers) && biData.customers.length > 0) {
                let html = '<div class="bi-customer-grid">';
                biData.customers.forEach(c => {
                    html += `
                        <div class="bi-cust-chip">
                            <span class="bi-cust-name">${c.name}</span>
                            <span class="bi-cust-due">₹${parseFloat(c.current_balance).toFixed(2)}</span>
                        </div>
                    `;
                });
                html += '</div>';
                detailsContainer.innerHTML = html;
            } else if (biData.low_stock_items && Array.isArray(biData.low_stock_items) && biData.low_stock_items.length > 0) {
                let html = '<div class="bi-customer-grid">';
                biData.low_stock_items.forEach(item => {
                    html += `
                        <div class="bi-cust-chip bi-stock-alert">
                            <span class="bi-cust-name">${item.name}</span>
                            <span class="bi-cust-due">${item.stock_qty} ${item.unit} left (Alert: ${item.min_stock_alert})</span>
                        </div>
                    `;
                });
                html += '</div>';
                detailsContainer.innerHTML = html;
            } else {
                detailsContainer.innerHTML = '';
            }
        }

        biCard.style.display = 'block';
        biCard.scrollIntoView({ behavior: 'smooth', block: 'nearest' });

        // Speak the answer aloud using browser SpeechSynthesis
        if (biData.spoken_answer) {
            speakAudioFeedback(biData.spoken_answer);
        }
    }

    // -------------------------------------------------------------
    // 7. Modals: Confirmation & Clarification
    // -------------------------------------------------------------
    function showConfirmationModal(parsed) {
        setAppState('CONFIRMATION');

        // Style type pill
        previewTxType.innerText = parsed.intent;
        previewTxType.className = 'type-pill';
        if (parsed.intent === 'CREDIT_GIVEN') previewTxType.classList.add('type-credit');
        else if (parsed.intent === 'EXPENSE') previewTxType.classList.add('type-expense');
        else if (parsed.intent in ('REPAYMENT', 'CREDIT_REPAID')) previewTxType.classList.add('type-repayment');

        // Amount & Details
        previewAmount.innerText = `₹${parseFloat(parsed.amount).toFixed(2)}`;
        previewDescription.innerText = parsed.description || 'Shop transaction';
        previewDate.innerText = parsed.date_reference ? parsed.date_reference.toUpperCase() : 'Today';
        previewSpeech.innerText = `"${parsed.original_transcript}"`;

        // Customer
        if (parsed.customer_name) {
            previewCustomerRow.style.display = 'flex';
            previewCustomer.innerText = parsed.customer_name;
        } else {
            previewCustomerRow.style.display = 'none';
        }

        // Pre-fill edit inputs
        editAmountInput.value = parsed.amount;
        editCustomerInput.value = parsed.customer_name || '';
        editInputsCard.style.display = 'none'; // Hide edit mode initially
        btnEditTx.innerText = 'EDIT';

        // Audio Prompt text
        let audioMessage = '';
        if (parsed.intent === 'CREDIT_GIVEN') {
            audioMessage = `${parsed.customer_name} ge ${parsed.amount} rupees udhari record madona? Confirm madi.`;
        } else if (parsed.intent in ('REPAYMENT', 'CREDIT_REPAID')) {
            audioMessage = `${parsed.customer_name} inda ${parsed.amount} rupees repayment bandide. Confirm madi.`;
        } else if (parsed.intent === 'EXPENSE') {
            audioMessage = `${parsed.amount} rupees expense record madona? Confirm madi.`;
        } else {
            audioMessage = `${parsed.amount} rupees sale record madona? Confirm madi.`;
        }

        voiceFeedbackText.innerText = `"${audioMessage}"`;
        confirmModalOverlay.classList.add('active');

        // Speak aloud
        speakAudioFeedback(audioMessage);
    }

    function showClarificationModal(reason, originalSpeech) {
        clarifyMessageText.innerText = reason || 'Could not fully understand. Please clarify details.';
        clarifySpeechText.innerText = `"${originalSpeech}"`;
        clarifyModalOverlay.classList.add('active');

        speakAudioFeedback(reason || 'Clarification needed. Please speak again.');
    }

    // Modal Close / Cancel Handlers
    function closeAllModals() {
        confirmModalOverlay.classList.remove('active');
        clarifyModalOverlay.classList.remove('active');
        currentParsedData = null;
        if ('speechSynthesis' in window) window.speechSynthesis.cancel();
        if (currentState === 'CONFIRMATION') {
            setAppState('READY', 'Transaction cancelled.');
            showToast('Transaction cancelled', false);
        }
    }

    closeModalBtn.addEventListener('click', closeAllModals);
    btnCancelTx.addEventListener('click', closeAllModals);
    closeClarifyBtn.addEventListener('click', closeAllModals);

    btnClarifyRetry.addEventListener('click', () => {
        closeAllModals();
        if (recognition) {
            try { recognition.start(); } catch (e) {}
        }
    });

    // Toggle Edit Mode in Confirmation Modal
    btnEditTx.addEventListener('click', () => {
        if (editInputsCard.style.display === 'none') {
            editInputsCard.style.display = 'block';
            btnEditTx.innerText = 'APPLY TWEAKS';
        } else {
            // Apply tweaked values
            const newAmt = parseFloat(editAmountInput.value);
            const newCust = editCustomerInput.value.trim();
            if (newAmt > 0) {
                currentParsedData.amount = newAmt;
                previewAmount.innerText = `₹${newAmt.toFixed(2)}`;
            }
            if (newCust) {
                currentParsedData.customer_name = newCust;
                previewCustomer.innerText = newCust;
                previewCustomerRow.style.display = 'flex';
            }
            editInputsCard.style.display = 'none';
            btnEditTx.innerText = 'EDIT';
            showToast('Transaction preview updated', false);
        }
    });

    // -------------------------------------------------------------
    // 8. Confirm & Save Transaction to Backend SQLite DB
    // -------------------------------------------------------------
    async function confirmTransactionAction() {
        if (!currentParsedData || isSaving) return;

        // If edit mode was open, capture latest edited inputs directly
        if (editInputsCard && editInputsCard.style.display !== 'none') {
            const newAmt = parseFloat(editAmountInput.value);
            const newCust = editCustomerInput.value.trim();
            if (newAmt > 0) currentParsedData.amount = newAmt;
            if (newCust) currentParsedData.customer_name = newCust;
        }

        isSaving = true;
        btnConfirmTx.disabled = true;
        btnConfirmTx.innerHTML = '<span>SAVING...</span>';

        try {
            const payload = {
                intent: currentParsedData.intent,
                amount: currentParsedData.amount,
                customer_name: currentParsedData.customer_name,
                description: currentParsedData.description,
                raw_voice_input: currentParsedData.original_transcript,
                language: selectedLang
            };

            const response = await fetch('/api/transactions/confirm', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });

            const result = await response.json();

            if (result.success) {
                closeAllModals();

                let feedbackMsg = `₹${payload.amount.toFixed(2)} ${payload.intent.replace('_', ' ')} saved!`;
                if (result.new_balance !== null && result.new_balance !== undefined) {
                    feedbackMsg += ` ${payload.customer_name}'s Khata balance: ₹${result.new_balance.toFixed(2)}`;
                }

                setAppState('SAVED', feedbackMsg);
                showToast(feedbackMsg, false);
                speakAudioFeedback("Entry confirmed and saved successfully! • ಸೇವ್ ಆಯ್ತು!");

                // Refresh dashboard statistics and transaction table immediately
                await loadDashboardStats();
            } else {
                // Friendly error handling (e.g., Repayment exceeds balance)
                showToast(result.error || 'Failed to save transaction', true);
                speakAudioFeedback(result.error || 'Transaction could not be saved.');
            }
        } catch (err) {
            console.error('Error saving transaction:', err);
            showToast('Network error while saving. Please check backend connection.', true);
        } finally {
            isSaving = false;
            btnConfirmTx.disabled = false;
            btnConfirmTx.innerHTML = '<span>CONFIRM & SAVE</span><span class="btn-arrow">✓</span>';
        }
    }

    btnConfirmTx.addEventListener('click', confirmTransactionAction);

    // -------------------------------------------------------------
    // 9. Manual Input & Quick Demo Chips
    // -------------------------------------------------------------
    function handleManualInput() {
        const text = manualTextInput.value.trim();
        if (!text) return;
        manualTextInput.value = '';
        processVoiceTranscript(text);
    }

    sendManualBtn.addEventListener('click', handleManualInput);
    manualTextInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') handleManualInput();
    });

    // Demo Chips Click Event
    demoChips.forEach(chip => {
        chip.addEventListener('click', () => {
            const phrase = chip.getAttribute('data-phrase');
            manualTextInput.value = phrase;
            processVoiceTranscript(phrase);
        });
    });

    // -------------------------------------------------------------
    // 10. Dashboard Stats & Filterable Transaction History
    // -------------------------------------------------------------
    async function loadDashboardStats() {
        try {
            const res = await fetch('/api/dashboard/stats');
            const data = await res.json();

            if (data.success && data.metrics) {
                const m = data.metrics;
                valTodaySales.innerText = `₹${m.today_sales.toLocaleString('en-IN', { minimumFractionDigits: 2 })}`;
                valTodayExpenses.innerText = `₹${m.today_expenses.toLocaleString('en-IN', { minimumFractionDigits: 2 })}`;
                valOutstandingCredit.innerText = `₹${m.outstanding_credit.toLocaleString('en-IN', { minimumFractionDigits: 2 })}`;
                valTxCount.innerText = m.transaction_count;

                allTransactions = data.recent_transactions || [];
                renderFilteredTransactions();
            }
        } catch (err) {
            console.error('Failed to load dashboard stats:', err);
        }
    }

    function renderFilteredTransactions() {
        let filtered = allTransactions;
        if (activeFilter !== 'ALL') {
            filtered = allTransactions.filter(tx => {
                if (activeFilter === 'CREDIT_REPAID') {
                    return tx.tx_type === 'CREDIT_REPAID' || tx.tx_type === 'REPAYMENT';
                }
                return tx.tx_type === activeFilter;
            });
        }

        if (!filtered || filtered.length === 0) {
            txTableBody.innerHTML = `<tr><td colspan="7" class="empty-cell">No transactions found for filter '${activeFilter}'.</td></tr>`;
            return;
        }

        txTableBody.innerHTML = filtered.map(tx => {
            let amountClass = 'tx-amount-green';
            let typePillClass = '';
            if (tx.tx_type === 'EXPENSE') {
                amountClass = 'tx-amount-rose';
                typePillClass = 'type-expense';
            } else if (tx.tx_type === 'CREDIT_GIVEN') {
                amountClass = 'tx-amount-amber';
                typePillClass = 'type-credit';
            } else if (tx.tx_type === 'REPAYMENT' || tx.tx_type === 'CREDIT_REPAID') {
                amountClass = 'tx-amount-teal';
                typePillClass = 'type-repayment';
            }

            const timeStr = tx.created_at ? tx.created_at.substring(0, 16) : 'Just now';
            const customerStr = tx.customer_name ? `<strong>${tx.customer_name}</strong> • ${tx.description}` : tx.description;

            return `
                <tr>
                    <td class="tx-id">#${tx.id}</td>
                    <td><span class="type-pill ${typePillClass}">${tx.tx_type}</span></td>
                    <td>${customerStr}</td>
                    <td class="speech-cell"><em>"${tx.raw_voice_input || '-'}"</em></td>
                    <td class="tx-amount ${amountClass}">₹${parseFloat(tx.total_amount).toFixed(2)}</td>
                    <td class="tx-time">${timeStr}</td>
                    <td><span class="status-badge badge-green">${tx.status}</span></td>
                </tr>
            `;
        }).join('');
    }

    // Filter Buttons Click
    filterButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            filterButtons.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            activeFilter = btn.getAttribute('data-filter');
            renderFilteredTransactions();
        });
    });

    refreshTxBtn.addEventListener('click', loadDashboardStats);

    // Business Intelligence Card Controls (Phase 7)
    const biReplayVoiceBtn = document.getElementById('biReplayVoiceBtn');
    if (biReplayVoiceBtn) {
        biReplayVoiceBtn.addEventListener('click', () => {
            const spokenEl = document.getElementById('biSpokenText');
            if (spokenEl) {
                const text = spokenEl.innerText.replace(/^"|"$/g, '').trim();
                if (text) speakAudioFeedback(text);
            }
        });
    }

    const closeBiBtn = document.getElementById('closeBiBtn');
    if (closeBiBtn) {
        closeBiBtn.addEventListener('click', () => {
            const biCard = document.getElementById('biResultCard');
            if (biCard) biCard.style.display = 'none';
        });
    }

    // Initial Load
    loadDashboardStats();
});

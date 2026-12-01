/**
 * VyapaarVoice - Settings & Preferences Controller (Phase 8)
 *
 * Manages shop profile persistence in SQLite, voice speed/pitch preferences,
 * live microphone hardware permission detection, and safe prototype data resets.
 */

document.addEventListener('DOMContentLoaded', () => {
    // -------------------------------------------------------------
    // 1. DOM Elements
    // -------------------------------------------------------------
    const settingShopName = document.getElementById('settingShopName');
    const settingOwnerName = document.getElementById('settingOwnerName');
    const settingPhone = document.getElementById('settingPhone');
    const settingAddress = document.getElementById('settingAddress');
    const saveShopProfileBtn = document.getElementById('saveShopProfileBtn');

    const settingLanguage = document.getElementById('settingLanguage');
    const micPermissionStatus = document.getElementById('micPermissionStatus');
    const speechApiStatus = document.getElementById('speechApiStatus');
    const testMicBtn = document.getElementById('testMicBtn');

    const voiceRateSlider = document.getElementById('voiceRateSlider');
    const valVoiceRate = document.getElementById('valVoiceRate');
    const voicePitchSlider = document.getElementById('voicePitchSlider');
    const valVoicePitch = document.getElementById('valVoicePitch');
    const voiceSelectDropdown = document.getElementById('voiceSelectDropdown');
    const btnTestVoiceAudio = document.getElementById('btnTestVoiceAudio');
    const saveVoiceSettingsBtn = document.getElementById('saveVoiceSettingsBtn');

    // Reset Modal
    const btnOpenResetModal = document.getElementById('btnOpenResetModal');
    const resetModalOverlay = document.getElementById('resetModalOverlay');
    const closeResetModal = document.getElementById('closeResetModal');
    const cancelResetBtn = document.getElementById('cancelResetBtn');
    const resetConfirmInput = document.getElementById('resetConfirmInput');
    const confirmResetBtn = document.getElementById('confirmResetBtn');
    const btnExitDemoSession = document.getElementById('btnExitDemoSession');

    const navShopName = document.getElementById('navShopName');
    const navShopLoc = document.getElementById('navShopLoc');

    let availableVoices = [];

    // -------------------------------------------------------------
    // 2. Load Settings from SQLite Backend
    // -------------------------------------------------------------
    async function loadSettings() {
        try {
            const response = await fetch('/api/settings');
            const data = await response.json();

            if (data.success && data.settings) {
                const s = data.settings;
                if (s.shop_name) settingShopName.value = s.shop_name;
                if (s.owner_name) settingOwnerName.value = s.owner_name;
                if (s.phone) settingPhone.value = s.phone;
                if (s.address) settingAddress.value = s.address;

                if (navShopName && s.shop_name) navShopName.innerText = s.shop_name;
                if (navShopLoc && s.address) navShopLoc.innerText = `📍 ${s.address}`;

                if (s.language && settingLanguage) settingLanguage.value = s.language;
                if (s.voice_rate && voiceRateSlider) {
                    voiceRateSlider.value = s.voice_rate;
                    valVoiceRate.innerText = s.voice_rate;
                }
                if (s.voice_pitch && voicePitchSlider) {
                    voicePitchSlider.value = s.voice_pitch;
                    valVoicePitch.innerText = s.voice_pitch;
                }
            }
        } catch (err) {
            console.error('Failed to load settings:', err);
        }
    }

    // -------------------------------------------------------------
    // 3. Save Shop Profile
    // -------------------------------------------------------------
    async function handleSaveShopProfile() {
        const shopName = settingShopName.value.trim();
        const ownerName = settingOwnerName.value.trim();
        const phone = settingPhone.value.trim();
        const address = settingAddress.value.trim();

        if (!shopName) {
            showToast('Shop name is required.', true);
            settingShopName.focus();
            return;
        }

        saveShopProfileBtn.disabled = true;
        saveShopProfileBtn.innerText = 'Saving...';

        try {
            const response = await fetch('/api/settings', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    shop_name: shopName,
                    owner_name: ownerName,
                    phone: phone,
                    address: address
                })
            });

            const data = await response.json();

            if (!data.success) {
                showToast(data.error || 'Failed to save shop profile.', true);
                return;
            }

            if (navShopName) navShopName.innerText = shopName;
            if (navShopLoc && address) navShopLoc.innerText = `📍 ${address}`;

            showToast('Shop profile updated successfully!');

        } catch (err) {
            console.error('Profile save error:', err);
            showToast('Network error saving profile.', true);
        } finally {
            saveShopProfileBtn.disabled = false;
            saveShopProfileBtn.innerText = 'Save Profile';
        }
    }

    // -------------------------------------------------------------
    // 4. Voice Preferences & Audio Testing
    // -------------------------------------------------------------
    function populateVoices() {
        if (!('speechSynthesis' in window)) return;
        availableVoices = window.speechSynthesis.getVoices();

        if (!voiceSelectDropdown) return;
        let html = '<option value="">Default System Voice</option>';

        availableVoices.forEach((v, idx) => {
            const isIndic = v.lang.includes('kn') || v.lang.includes('hi') || v.lang.includes('en-IN');
            const indicStar = isIndic ? '⭐ ' : '';
            html += `<option value="${idx}">${indicStar}${v.name} (${v.lang})</option>`;
        });

        voiceSelectDropdown.innerHTML = html;
    }

    if ('speechSynthesis' in window) {
        window.speechSynthesis.onvoiceschanged = populateVoices;
        populateVoices();
    }

    if (voiceRateSlider) {
        voiceRateSlider.addEventListener('input', (e) => {
            valVoiceRate.innerText = parseFloat(e.target.value).toFixed(2);
        });
    }

    if (voicePitchSlider) {
        voicePitchSlider.addEventListener('input', (e) => {
            valVoicePitch.innerText = parseFloat(e.target.value).toFixed(2);
        });
    }

    function handleTestVoice() {
        if (!('speechSynthesis' in window)) {
            showToast('Speech synthesis not supported in this browser.', true);
            return;
        }

        window.speechSynthesis.cancel();

        const lang = settingLanguage.value;
        let testPhrase = "Welcome to Shree Lakshmi Provision Store, Mysuru. VyapaarVoice assistant is active.";

        if (lang === 'kn-IN') {
            testPhrase = "ಶ್ರೀ ಲಕ್ಷ್ಮಿ ಪ್ರಾವಿಷನ್ ಸ್ಟೋರ್ ಗೆ ಸ್ವಾಗತ. ವ್ಯಾಪಾರ ವಾಯ್ಸ್ ಸಹಾಯಕ ಸಿದ್ಧವಾಗಿದೆ.";
        } else if (lang === 'kanglish') {
            testPhrase = "Shree Lakshmi Provision Store ge swagatha. VyapaarVoice assistant ready aagide.";
        } else if (lang === 'hi-IN') {
            testPhrase = "श्री लक्ष्मी प्रोविजन स्टोर में आपका स्वागत है. व्यापार वॉइस सहायक तैयार है.";
        }

        const utterance = new SpeechSynthesisUtterance(testPhrase);
        utterance.rate = parseFloat(voiceRateSlider.value) || 1.0;
        utterance.pitch = parseFloat(voicePitchSlider.value) || 1.0;

        const selectedIndex = voiceSelectDropdown.value;
        if (selectedIndex !== '' && availableVoices[selectedIndex]) {
            utterance.voice = availableVoices[selectedIndex];
        } else {
            // Find matched voice
            if (lang === 'kn-IN') {
                const kn = availableVoices.find(v => v.lang.includes('kn'));
                if (kn) utterance.voice = kn;
            } else if (lang === 'hi-IN') {
                const hi = availableVoices.find(v => v.lang.includes('hi'));
                if (hi) utterance.voice = hi;
            } else {
                const en = availableVoices.find(v => v.lang.includes('en-IN') || v.lang.includes('en'));
                if (en) utterance.voice = en;
            }
        }

        window.speechSynthesis.speak(utterance);
        showToast(`Playing sample audio: "${testPhrase.substring(0, 35)}..."`);
    }

    async function handleSaveVoiceSettings() {
        const lang = settingLanguage.value;
        const rate = voiceRateSlider.value;
        const pitch = voicePitchSlider.value;

        saveVoiceSettingsBtn.disabled = true;
        saveVoiceSettingsBtn.innerText = 'Saving...';

        try {
            const response = await fetch('/api/settings', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    language: lang,
                    voice_rate: rate,
                    voice_pitch: pitch
                })
            });

            const data = await response.json();
            if (data.success) {
                showToast('Voice preferences saved successfully!');
            } else {
                showToast(data.error || 'Failed to save preferences.', true);
            }
        } catch (err) {
            console.error('Error saving voice settings:', err);
            showToast('Network error saving voice settings.', true);
        } finally {
            saveVoiceSettingsBtn.disabled = false;
            saveVoiceSettingsBtn.innerText = 'Save Voice Settings';
        }
    }

    // -------------------------------------------------------------
    // 5. Hardware Permission & Browser API Inspection
    // -------------------------------------------------------------
    async function checkMicrophonePermission() {
        // Web Speech API check
        const hasSTT = ('webkitSpeechRecognition' in window) || ('SpeechRecognition' in window);
        if (speechApiStatus) {
            speechApiStatus.innerHTML = hasSTT
                ? '<span style="color:#34d399;">✓ Supported (Chrome / Edge)</span>'
                : '<span style="color:#fb7185;">✗ Fallback Mode (Manual text available)</span>';
        }

        // Hardware Permissions API check
        if (navigator.permissions && navigator.permissions.query) {
            try {
                const result = await navigator.permissions.query({ name: 'microphone' });
                updatePermissionBadge(result.state);
                result.onchange = () => updatePermissionBadge(result.state);
            } catch (err) {
                // Some browsers don't support query for microphone
                updatePermissionBadge('prompt');
            }
        } else {
            updatePermissionBadge('prompt');
        }
    }

    function updatePermissionBadge(state) {
        if (!micPermissionStatus) return;
        if (state === 'granted') {
            micPermissionStatus.innerHTML = '<span style="color:#34d399;">✓ Granted (Ready for voice)</span>';
        } else if (state === 'denied') {
            micPermissionStatus.innerHTML = '<span style="color:#fb7185;">✗ Blocked (Allow in browser site settings)</span>';
        } else {
            micPermissionStatus.innerHTML = '<span style="color:#fbbf24;">⚡ Prompt on Click</span>';
        }
    }

    async function handleTestMicrophone() {
        try {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            updatePermissionBadge('granted');
            showToast('Microphone access verified and working!');
            // Stop tracks immediately after testing
            stream.getTracks().forEach(track => track.stop());
        } catch (err) {
            updatePermissionBadge('denied');
            showToast('Microphone permission was denied by user or system.', true);
        }
    }

    // -------------------------------------------------------------
    // 6. Account Data Reset Handling
    // -------------------------------------------------------------
    function openResetModal() {
        resetConfirmInput.value = '';
        confirmResetBtn.disabled = true;
        resetModalOverlay.classList.add('active');
        resetConfirmInput.focus();
    }

    if (resetConfirmInput) {
        resetConfirmInput.addEventListener('input', (e) => {
            const matches = e.target.value.trim() === 'RESET';
            confirmResetBtn.disabled = !matches;
        });
    }

    async function handleConfirmReset() {
        const confirmation = resetConfirmInput.value.trim();
        if (confirmation !== 'RESET') return;

        confirmResetBtn.disabled = true;
        confirmResetBtn.innerText = 'Resetting...';

        try {
            const response = await fetch('/api/settings/reset-data', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ confirmation: 'RESET' })
            });

            const data = await response.json();

            if (!data.success) {
                showToast(data.error || 'Failed to reset data.', true);
                confirmResetBtn.disabled = false;
                confirmResetBtn.innerText = 'Confirm Reset';
                return;
            }

            showToast(data.message || 'Demo data successfully reset to clean baseline!');
            resetModalOverlay.classList.remove('active');

        } catch (err) {
            console.error('Reset data error:', err);
            showToast('Network error during data reset.', true);
        } finally {
            confirmResetBtn.disabled = false;
            confirmResetBtn.innerText = 'Confirm Reset';
        }
    }

    function handleExitDemoSession() {
        if (confirm('Exit demo session and return to fresh dashboard?')) {
            localStorage.clear();
            sessionStorage.clear();
            window.location.href = '/';
        }
    }

    // -------------------------------------------------------------
    // 7. Toast Notification Helper
    // -------------------------------------------------------------
    function showToast(message, isError = false) {
        const container = document.getElementById('toastContainer');
        if (!container) return;

        const toast = document.createElement('div');
        toast.className = `toast ${isError ? 'toast-error' : 'toast-success'}`;
        toast.innerText = message;
        container.appendChild(toast);

        setTimeout(() => {
            toast.style.opacity = '0';
            setTimeout(() => toast.remove(), 300);
        }, 3500);
    }

    // -------------------------------------------------------------
    // 8. Event Wiring
    // -------------------------------------------------------------
    if (saveShopProfileBtn) saveShopProfileBtn.addEventListener('click', handleSaveShopProfile);
    if (btnTestVoiceAudio) btnTestVoiceAudio.addEventListener('click', handleTestVoice);
    if (saveVoiceSettingsBtn) saveVoiceSettingsBtn.addEventListener('click', handleSaveVoiceSettings);
    if (testMicBtn) testMicBtn.addEventListener('click', handleTestMicrophone);

    if (btnOpenResetModal) btnOpenResetModal.addEventListener('click', openResetModal);
    if (closeResetModal) closeResetModal.addEventListener('click', () => resetModalOverlay.classList.remove('active'));
    if (cancelResetBtn) cancelResetBtn.addEventListener('click', () => resetModalOverlay.classList.remove('active'));
    if (confirmResetBtn) confirmResetBtn.addEventListener('click', handleConfirmReset);
    if (btnExitDemoSession) btnExitDemoSession.addEventListener('click', handleExitDemoSession);

    // Initial Executions
    loadSettings();
    checkMicrophonePermission();
});

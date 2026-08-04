let token = localStorage.getItem('token') || null;
let refreshToken = localStorage.getItem('refresh_token') || null;
let currentUser = null;
let selectedLevel = 'B1';
let currentTheme = localStorage.getItem('theme') || 'dark';

// Client-Side Cache System
const apiCache = {
    dashboard: { data: null, timestamp: 0 },
    stats: { data: null, timestamp: 0 },
    achievements: { data: null, timestamp: 0 },
    coursesMap: { data: null, timestamp: 0 }
};

const CACHE_TTL_MS = 15000;

// Workout & Active Cloud Save State
let currentLessonData = null;
let currentStageIndex = 0;
let currentStepIndex = 1;
let currentSubIndex = 0;
let activeSessionData = null;
let finalTestAnswers = [];
let finalTestQuestions = [];
let finalTestIndex = 0;
let isFinalTestActive = false;

// Cosmetics Icon Dictionaries
const COSMETIC_ICONS = {
    avatars: { cat: '🐱', panda: '🐼', samurai: '🥷', astronaut: '👨‍🚀', dragon: '🐲' },
    badges: { novice: '🌱', scholar: '🎓', master: '⚡', academic: '🏛️', none: '' },
    pets: { none: '', doge: '🐕', dragon: '🐉', owl: '🦉', fox: '🦊' }
};

document.addEventListener('DOMContentLoaded', () => {
    initTheme();
    initBottomNav();
    if (token) {
        fetchUserProfile();
    } else {
        showAuth();
    }
});

function clearApiCache() {
    apiCache.dashboard = { data: null, timestamp: 0 };
    apiCache.stats = { data: null, timestamp: 0 };
    apiCache.achievements = { data: null, timestamp: 0 };
    apiCache.coursesMap = { data: null, timestamp: 0 };
}

// ==================== COSMETICS RENDERING ENGINE (REQ 1) ====================

function renderUserCosmeticAvatarHTML(user, sizePx = 48) {
    if (!user) return '<div class="user-avatar-circle border-default">🐱</div>';

    const avatarIcon = COSMETIC_ICONS.avatars[user.avatar_id] || '🐱';
    const borderClass = user.border_id ? `border-${user.border_id}` : 'border-default';
    const badgeIcon = COSMETIC_ICONS.badges[user.badge_id] || '';
    const petIcon = COSMETIC_ICONS.pets[user.pet_id] || '';

    const badgeHTML = badgeIcon ? `<div class="user-badge-tag">${badgeIcon}</div>` : '';
    const petHTML = petIcon ? `<span class="user-pet-tag">${petIcon}</span>` : '';

    const fontPx = Math.round(sizePx * 0.55);

    return `
        <div class="user-avatar-frame-container">
            <div class="user-avatar-circle ${borderClass}" style="width: ${sizePx}px; height: ${sizePx}px; font-size: ${fontPx}px;">
                ${avatarIcon}
                ${badgeHTML}
            </div>
            ${petHTML}
        </div>
    `;
}

// ==================== REAL-TIME CLOUD SAVE LOGIC ====================

async function saveActiveSessionToCloud() {
    if (!currentLessonData || isFinalTestActive) return;

    const totalSteps = 4 * 5;
    const currentCompletedSteps = (currentStageIndex * 5) + (currentStepIndex - 1);
    const progressPct = Math.min(99.0, roundVal((currentCompletedSteps / totalSteps) * 100, 1));

    try {
        await fetch('/api/workout/cloud-save', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
            body: JSON.stringify({
                level_code: currentLessonData.level,
                lesson_num: currentLessonData.lesson_num,
                stage_index: currentStageIndex,
                step_index: currentStepIndex,
                sub_index: currentSubIndex,
                correct_count: 0,
                incorrect_count: 0,
                lives_remaining: currentUser ? currentUser.lives : 5,
                progress_percent: progressPct
            })
        });
    } catch (err) { console.error('Cloud save failed:', err); }
}

async function clearActiveCloudSession() {
    try {
        await fetch('/api/workout/clear-session', {
            method: 'POST',
            headers: { 'Authorization': `Bearer ${token}` }
        });
    } catch (err) { console.error('Clear cloud session failed:', err); }
}

async function resumeSavedWorkout() {
    try {
        const res = await fetch('/api/workout/active-session', { headers: { 'Authorization': `Bearer ${token}` } });
        if (!res.ok) return;
        const session = await res.json();
        if (!session.has_active_session) return;

        const wRes = await fetch(`/api/words/lesson-workout/${session.level_code}/${session.lesson_num}`, {
            headers: { 'Authorization': `Bearer ${token}` }
        });
        if (!wRes.ok) {
            const errData = await wRes.json().catch(() => ({}));
            showToast(`⚠️ Не удалось восстановить урок: ${errData.detail || 'Ошибка сервера'}`);
            clearActiveCloudSession();
            return;
        }

        currentLessonData = await wRes.json();
        currentStageIndex = session.stage_index;
        currentStepIndex = session.step_index;
        currentSubIndex = session.sub_index;
        isFinalTestActive = false;

        document.getElementById('questionContainer').style.display = 'block';
        document.getElementById('workoutCompletionContainer').style.display = 'none';
        switchView('quiz');
        renderStageStep();
        showToast(`☁️ Урок восстановлен: Этап ${currentStageIndex + 1}, Шаг ${currentStepIndex}`);
    } catch (err) { console.error(err); }
}

async function logWordErrorToCloud(wordId) {
    try {
        await fetch('/api/adaptive/log-error', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
            body: JSON.stringify({ word_id: wordId })
        });
    } catch (err) { console.error('Error logging failed:', err); }
}

function roundVal(num, decimals) {
    return Number(Math.round(num + 'e' + decimals) + 'e-' + decimals);
}

// ==================== AUDIO SYNTHESIZER ====================

const audioCtx = new (window.AudioContext || window.webkitAudioContext)();

function playSound(type) {
    if (audioCtx.state === 'suspended') audioCtx.resume();
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    osc.connect(gain);
    gain.connect(audioCtx.destination);
    const now = audioCtx.currentTime;

    if (type === 'correct') {
        osc.type = 'sine';
        osc.frequency.setValueAtTime(523.25, now);
        osc.frequency.setValueAtTime(659.25, now + 0.1);
        gain.gain.setValueAtTime(0.15, now);
        gain.gain.exponentialRampToValueAtTime(0.01, now + 0.3);
        osc.start(now); osc.stop(now + 0.3);
    } else if (type === 'wrong') {
        osc.type = 'sawtooth';
        osc.frequency.setValueAtTime(180, now);
        osc.frequency.setValueAtTime(130, now + 0.15);
        gain.gain.setValueAtTime(0.2, now);
        gain.gain.exponentialRampToValueAtTime(0.01, now + 0.35);
        osc.start(now); osc.stop(now + 0.35);
    } else if (type === 'levelup') {
        osc.type = 'triangle';
        osc.frequency.setValueAtTime(440, now);
        osc.frequency.setValueAtTime(554.37, now + 0.1);
        osc.frequency.setValueAtTime(659.25, now + 0.2);
        osc.frequency.setValueAtTime(880, now + 0.3);
        gain.gain.setValueAtTime(0.2, now);
        gain.gain.exponentialRampToValueAtTime(0.01, now + 0.6);
        osc.start(now); osc.stop(now + 0.6);
    } else if (type === 'buy') {
        osc.type = 'sine';
        osc.frequency.setValueAtTime(987.77, now);
        osc.frequency.setValueAtTime(1318.51, now + 0.08);
        gain.gain.setValueAtTime(0.15, now);
        gain.gain.exponentialRampToValueAtTime(0.01, now + 0.25);
        osc.start(now); osc.stop(now + 0.25);
    }
}

function triggerConfetti() {
    if (window.confetti) {
        window.confetti({ particleCount: 90, spread: 80, origin: { y: 0.6 } });
    }
}

// ==================== THEME MANAGEMENT ====================

function initTheme() {
    document.documentElement.setAttribute('data-theme', currentTheme);
    updateThemeIcons();
}

function toggleTheme() {
    currentTheme = currentTheme === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', currentTheme);
    localStorage.setItem('theme', currentTheme);
    updateThemeIcons();
}

function updateThemeIcons() {
    const sunIcon = document.getElementById('sunIcon');
    const moonIcon = document.getElementById('moonIcon');
    if (!sunIcon || !moonIcon) return;
    sunIcon.style.display = currentTheme === 'dark' ? 'block' : 'none';
    moonIcon.style.display = currentTheme === 'dark' ? 'none' : 'block';
}

// ==================== AUTHENTICATION & REFRESH TOKENS ====================

let isRegisterMode = false;

function showAuth() {
    document.getElementById('mainHeader').style.display = 'none';
    document.getElementById('bottomNav').style.display = 'none';
    document.getElementById('appSection').style.display = 'none';
    document.getElementById('authSection').style.display = 'block';
}

function toggleAuthMode() {
    isRegisterMode = !isRegisterMode;
    const title = document.getElementById('authTitle');
    const submitBtn = document.getElementById('authSubmitBtn');
    const toggleText = document.getElementById('authToggleText');

    if (isRegisterMode) {
        title.innerText = 'Регистрация в English Academy';
        submitBtn.innerText = 'Создать аккаунт';
        toggleText.innerHTML = 'Уже есть аккаунт? <span>Войти</span>';
    } else {
        title.innerText = 'Вход в English Academy';
        submitBtn.innerText = 'Войти в панель';
        toggleText.innerHTML = 'Ещё нет аккаунта? <span>Зарегистрироваться</span>';
    }
}

document.getElementById('authToggleText').addEventListener('click', toggleAuthMode);

async function handleAuth() {
    const usernameInput = document.getElementById('usernameInput').value.trim();
    const passwordInput = document.getElementById('passwordInput').value.trim();

    if (!usernameInput || !passwordInput) {
        showToast('Заполните все поля!');
        return;
    }

    const endpoint = isRegisterMode ? '/api/auth/register' : '/api/auth/login';

    try {
        const res = await fetch(endpoint, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username: usernameInput, password: passwordInput })
        });

        const data = await res.json();
        if (!res.ok) {
            showToast(data.detail || 'Ошибка авторизации!');
            return;
        }

        token = data.access_token;
        refreshToken = data.refresh_token;
        localStorage.setItem('token', token);
        localStorage.setItem('refresh_token', refreshToken);
        clearApiCache();
        showToast(isRegisterMode ? 'Аккаунт создан!' : 'С возвращением!');
        fetchUserProfile();

    } catch (err) { console.error(err); }
}

document.getElementById('logoutBtn').addEventListener('click', () => {
    token = null; refreshToken = null; currentUser = null;
    localStorage.removeItem('token');
    localStorage.removeItem('refresh_token');
    clearApiCache();
    showAuth();
});

async function fetchUserProfile() {
    try {
        let res = await fetch('/api/users/me', { headers: { 'Authorization': `Bearer ${token}` } });
        if (res.status === 401 && refreshToken) {
            const refRes = await fetch('/api/auth/refresh', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ refresh_token: refreshToken })
            });
            if (refRes.ok) {
                const refData = await refRes.json();
                token = refData.access_token;
                refreshToken = refData.refresh_token;
                localStorage.setItem('token', token);
                localStorage.setItem('refresh_token', refreshToken);
                res = await fetch('/api/users/me', { headers: { 'Authorization': `Bearer ${token}` } });
            } else {
                showAuth(); return;
            }
        }
        if (!res.ok) { showAuth(); return; }

        currentUser = await res.json();
        if (currentUser.favorite_course) {
            selectedLevel = currentUser.favorite_course;
        }
        updateHeaderStats();
        
        document.getElementById('authSection').style.display = 'none';
        document.getElementById('mainHeader').style.display = 'flex';
        document.getElementById('bottomNav').style.display = 'flex';
        document.getElementById('appSection').style.display = 'block';
        
        switchView('home');
    } catch (err) { showAuth(); }
}

function updateHeaderStats() {
    if (!currentUser) return;
    document.getElementById('streakCount').innerText = currentUser.streak_count;
    document.getElementById('livesCount').innerText = currentUser.is_admin ? '∞' : currentUser.lives;
    document.getElementById('gemsCount').innerText = currentUser.gems_balance;
    document.getElementById('xpCount').innerText = currentUser.xp;
}

function initBottomNav() {
    const tabs = document.querySelectorAll('.bottom-tab-btn');
    tabs.forEach(tab => {
        tab.addEventListener('click', () => {
            tabs.forEach(t => t.classList.remove('active'));
            tab.classList.add('active');
            switchView(tab.getAttribute('data-tab'));
        });
    });
}

function switchView(viewName) {
    document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
    
    if (viewName === 'home') {
        document.getElementById('homeView').classList.add('active');
        fetchDashboardSummary();
        fetchActivityCalendar();
    } else if (viewName === 'courses') {
        document.getElementById('coursesView').classList.add('active');
        fetchCoursesMap();
    } else if (viewName === 'srs') {
        document.getElementById('srsView').classList.add('active');
        fetchSRSHubData();
    } else if (viewName === 'leagues') {
        document.getElementById('leaguesView').classList.add('active');
        fetchLeagues();
    } else if (viewName === 'stats') {
        document.getElementById('statsView').classList.add('active');
        fetchStatsSummary();
    } else if (viewName === 'shop') {
        document.getElementById('shopView').classList.add('active');
        renderCosmeticsShop();
    } else if (viewName === 'profile') {
        document.getElementById('profileView').classList.add('active');
        renderProfileView();
    } else if (viewName === 'quiz') {
        document.getElementById('quizView').classList.add('active');
    }
}

// ==================== PLACEMENT TEST ENGINE ====================

async function startPlacementTest() {
    try {
        const res = await fetch('/api/placement-test/questions', { headers: { 'Authorization': `Bearer ${token}` } });
        if (!res.ok) return;
        const questions = await res.json();
        
        let pAnswers = [];
        for (let i = 0; i < questions.length; i++) {
            const q = questions[i];
            const optStr = q.options.map((o, idx) => `${idx + 1}. ${o}`).join('\n');
            const choice = prompt(`🎯 Placement Test (${i + 1}/10)\nСлово: "${q.word_en}" (${q.level})\nВыберите перевод:\n\n${optStr}`);
            
            let selectedOpt = '';
            if (choice && parseInt(choice) >= 1 && parseInt(choice) <= 4) {
                selectedOpt = q.options[parseInt(choice) - 1];
            } else if (choice) {
                selectedOpt = choice.trim();
            }
            pAnswers.push({ word_id: q.id, selected_option: selectedOpt });
        }

        const subRes = await fetch('/api/placement-test/submit', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
            body: JSON.stringify({ answers: pAnswers })
        });

        if (subRes.ok) {
            const result = await subRes.json();
            currentUser.placement_completed = true;
            currentUser.favorite_course = result.unlocked_course;
            selectedLevel = result.unlocked_course;
            playSound('levelup'); triggerConfetti();
            alert(`🎉 Результаты Placement Test:\n\nB1: ${result.b1_score_pct}%\nB2: ${result.b2_score_pct}%\n\n${result.message}`);
            fetchDashboardSummary();
        }
    } catch (err) { console.error(err); }
}

// ==================== DASHBOARD & SRS REPEAT BANNER ====================

async function fetchDashboardSummary() {
    const now = Date.now();
    if (apiCache.dashboard.data && (now - apiCache.dashboard.timestamp < CACHE_TTL_MS)) {
        renderDashboardSummary(apiCache.dashboard.data);
        return;
    }

    try {
        const res = await fetch('/api/dashboard/summary', { headers: { 'Authorization': `Bearer ${token}` } });
        if (!res.ok) return;

        const data = await res.json();
        apiCache.dashboard.data = data;
        apiCache.dashboard.timestamp = now;
        currentUser = data.user;
        updateHeaderStats();
        renderDashboardSummary(data);

    } catch (err) { console.error(err); }
}

function renderDashboardSummary(data) {
    document.getElementById('leagueBadgeText').innerText = data.league_name;
    document.getElementById('dashNextTitle').innerText = data.current_lesson_title;
    document.getElementById('dashLevel').innerText = currentUser.level;
    document.getElementById('dashXp').innerText = currentUser.xp;
    document.getElementById('dashLeague').innerText = data.league_name;

    const srsBanner = document.getElementById('srsDashboardBanner');
    const srsBtn = document.getElementById('srsDashBtn');

    if (data.srs_due_count > 0) {
        document.getElementById('srsDashBannerTitle').innerText = `Сегодня нужно повторить: ${data.srs_due_count} слов`;
        document.getElementById('srsDashBannerDesc').innerText = 'Повторите накопленные сложные слова по алгоритму Лейтнера (до 90 дней)';
        srsBtn.innerText = 'Начать повторение 🧠';
        srsBtn.style.display = 'inline-flex';
        srsBanner.style.display = 'flex';
    } else {
        document.getElementById('srsDashBannerTitle').innerText = 'Все повторения выполнены 🎉';
        document.getElementById('srsDashBannerDesc').innerText = 'Отличная работа! Сложных слов для повторения пока нет.';
        srsBtn.style.display = 'none';
        srsBanner.style.display = 'flex';
    }

    const resumeBanner = document.getElementById('resumeSessionBanner');
    const standardHero = document.getElementById('standardHeroCard');

    if (data.has_active_session && data.active_session_info) {
        const info = data.active_session_info;
        document.getElementById('resumeSessionTitle').innerText = `${info.lesson_title}`;
        document.getElementById('resumeSessionDesc').innerText = `Прогресс: ${info.progress_percent}% • Этап ${info.stage_index + 1} из 4`;
        resumeBanner.style.display = 'flex';
        standardHero.style.display = 'none';
    } else {
        resumeBanner.style.display = 'none';
        standardHero.style.display = 'flex';
    }

    const pBanner = document.getElementById('placementBanner');
    if (pBanner) {
        pBanner.style.display = currentUser.placement_completed ? 'none' : 'block';
    }

    const qContainer = document.getElementById('dashQuestsList');
    qContainer.innerHTML = '';
    data.daily_quests.forEach(q => {
        const item = document.createElement('div');
        item.style.cssText = 'display: flex; justify-content: space-between; align-items: center; font-size: 13px; padding: 10px 0; border-bottom: 1px solid var(--border-color);';
        
        let btnAction = `<span style="font-weight: 700; color: var(--text-muted);">${q.progress}/${q.target_count}</span>`;
        if (q.claimed) {
            btnAction = '<span style="font-weight: 700; color: var(--accent-green);">Забрано ✓</span>';
        } else if (q.completed) {
            btnAction = `<button class="btn-primary" style="padding: 4px 12px; font-size: 11px; width: auto;" onclick="claimQuestReward(${q.id})">Забрать +${q.gem_reward} 💎</button>`;
        }

        item.innerHTML = `
            <div>
                <strong>${escapeHtml(q.title)}</strong>
                <div style="font-size: 11px; color: var(--text-muted); margin-top: 2px;">${escapeHtml(q.description)} (${q.progress}/${q.target_count})</div>
            </div>
            <div>${btnAction}</div>
        `;
        qContainer.appendChild(item);
    });

    const achGrid = document.getElementById('dashAchGrid');
    achGrid.innerHTML = '';
    data.recent_achievements.slice(0, 4).forEach(ach => {
        const card = document.createElement('div');
        card.style.cssText = `padding: 14px; background: var(--bg-main); border: 1px solid var(--border-color); border-radius: var(--radius-sm); font-size: 13px; opacity: ${ach.unlocked ? 1 : 0.5};`;
        card.innerHTML = `
            <div style="font-size: 24px; margin-bottom: 4px;">${ach.icon}</div>
            <strong style="display: block; font-size: 13px;">${escapeHtml(ach.title)}</strong>
            <div style="font-size: 11px; color: var(--text-muted);">${escapeHtml(ach.description)}</div>
        `;
        achGrid.appendChild(card);
    });

    document.getElementById('dashWordsLearned').innerText = data.words_learned;
    document.getElementById('dashTotalWords').innerText = data.total_words;
    document.getElementById('dashProgressPct').innerText = `${data.course_progress_pct}%`;
    document.getElementById('dashProgressBarFill').style.width = `${data.course_progress_pct}%`;

    const srsCard = document.getElementById('dashSrsCard');
    if (data.srs_due_count > 0) {
        srsCard.innerHTML = `
            <div style="font-size: 14px; font-weight: 700; color: #a855f7; margin-bottom: 4px;">К повторению сегодня: ${data.srs_due_count} слов</div>
            <div style="font-size: 12px; color: var(--text-muted);">Слова: ${data.srs_next_words.join(', ')}</div>
        `;
    } else {
        srsCard.innerHTML = '<div style="color: var(--accent-green); font-weight: 600;">Очередь повторения пуста! Все слова повторены 🎉</div>';
    }
}

async function claimQuestReward(questId) {
    try {
        const res = await fetch(`/api/quests/claim/${questId}`, {
            method: 'POST',
            headers: { 'Authorization': `Bearer ${token}` }
        });
        if (!res.ok) return;

        const data = await res.json();
        currentUser.xp = data.new_xp;
        currentUser.gems_balance = data.new_gems;
        updateHeaderStats();
        clearApiCache();
        playSound('buy'); triggerConfetti();
        showToast(`🎉 Награда получена: +${data.gems_earned} 💎, +${data.xp_earned} XP!`);
        fetchDashboardSummary();
    } catch (err) { console.error(err); }
}

async function fetchActivityCalendar() {
    try {
        const res = await fetch('/api/users/activity-calendar', { headers: { 'Authorization': `Bearer ${token}` } });
        if (!res.ok) return;
        const data = await res.json();
        const grid = document.getElementById('heatmapGrid');
        grid.innerHTML = '';
        data.forEach(day => {
            const cell = document.createElement('div');
            cell.className = `cell lvl-${day.level}`;
            cell.title = `${day.date}: ${day.count} XP`;
            grid.appendChild(cell);
        });
    } catch (err) { console.error(err); }
}

// ==================== DEDICATED SRS PAGE ====================

async function fetchSRSHubData() {
    try {
        const res = await fetch('/api/adaptive/grouped-tests', { headers: { 'Authorization': `Bearer ${token}` } });
        if (!res.ok) return;
        const data = await res.json();

        document.getElementById('srsTotalCount').innerText = data.total_difficult_words;
        document.getElementById('srsTotalTests').innerText = data.total_tests;
        document.getElementById('profSrsCount').innerText = data.total_difficult_words;

        const testsContainer = document.getElementById('srsGroupedTestsContainer');
        testsContainer.innerHTML = '';

        if (data.tests.length === 0) {
            testsContainer.innerHTML = '<div style="grid-column: 1/-1; padding: 24px; background: var(--bg-card); border: 1px solid var(--accent-green); border-radius: var(--radius-md); text-align: center; color: var(--accent-green); font-weight: 700;">Все слова успешно повторены! Очередь пуста 🎉</div>';
        } else {
            data.tests.forEach(t => {
                const card = document.createElement('div');
                card.className = 'chapter-card';
                card.style.cssText = 'margin-bottom: 0; display: flex; flex-direction: column; justify-content: space-between; border-color: #a855f7;';
                card.innerHTML = `
                    <div>
                        <div style="font-size: 11px; font-weight: 800; color: #a855f7; text-transform: uppercase;">20-Word SRS Test</div>
                        <h3 style="font-size: 18px; margin: 4px 0;">${escapeHtml(t.title)}</h3>
                        <p style="font-size: 13px; color: var(--text-secondary);">${escapeHtml(t.description)}</p>
                    </div>
                    <button class="btn-primary" style="margin-top: 16px; background: #a855f7;" onclick="startSRSTestWorkout(${t.test_index})">
                        Запустить Тест №${t.test_index} 🚀
                    </button>
                `;
                testsContainer.appendChild(card);
            });
        }

        fetchDifficultWords();

    } catch (err) { console.error(err); }
}

async function startSRSTestWorkout(testIndex) {
    if (currentUser.lives <= 0 && !currentUser.is_admin) {
        showToast('Пополните жизни (❤️) в магазине!');
        switchView('shop');
        return;
    }

    try {
        const res = await fetch(`/api/words/srs-test-workout/${testIndex}`, { headers: { 'Authorization': `Bearer ${token}` } });
        if (!res.ok) {
            const errData = await res.json().catch(() => ({}));
            showToast(`⚠️ ${errData.detail || 'Не удалось загрузить тест. Попробуйте позже.'}`);
            return;
        }

        currentLessonData = await res.json();
        currentStageIndex = 0;
        currentStepIndex = 1;
        currentSubIndex = 0;
        isFinalTestActive = false;

        document.getElementById('questionContainer').style.display = 'block';
        document.getElementById('workoutCompletionContainer').style.display = 'none';
        switchView('quiz');
        renderStageStep();
        showToast(`🧠 Запущен 4-этапный SRS Тест №${testIndex}!`);
    } catch (err) { console.error(err); }
}

// ==================== DYNAMIC ADULT VERTICAL COURSE MAP ====================

async function fetchCoursesMap() {
    const container = document.getElementById('coursesMapContainer');
    container.innerHTML = '<p style="text-align: center; color: var(--text-muted);">Загрузка динамической карты уроков...</p>';

    try {
        const res = await fetch(`/api/courses/dynamic-map?level=${selectedLevel}`, { headers: { 'Authorization': `Bearer ${token}` } });
        if (!res.ok) return;
        const mapData = await res.json();
        container.innerHTML = '';

        const summaryHeader = document.createElement('div');
        summaryHeader.style.cssText = 'text-align: center; margin-bottom: 24px; font-size: 14px; color: var(--text-secondary);';
        summaryHeader.innerHTML = `Курс <strong>${mapData.level}</strong>: ${mapData.total_words} слов • <strong>${mapData.total_lessons} уроков</strong>`;
        container.appendChild(summaryHeader);

        const pathBox = document.createElement('div');
        pathBox.className = 'serpentine-path-container';

        mapData.nodes.forEach(n => {
            const wrapper = document.createElement('div');
            wrapper.className = 'serpentine-node-wrapper';

            let icon = '🔒';
            let stateClass = 'locked';
            let medalBadge = '';
            let gemBadge = '';

            if (n.completed) {
                stateClass = 'completed'; icon = '✓';
            } else if (n.is_current) {
                stateClass = 'current'; icon = '▶';
            } else if (n.unlocked) {
                stateClass = 'unlocked'; icon = n.lesson_num;
            } else {
                gemBadge = '<span class="node-gem-badge">100 💎</span>';
            }

            if (n.medal === 'gold') medalBadge = '<span style="font-size: 10px; margin-left: 2px;">🥇</span>';

            wrapper.innerHTML = `
                <div class="node-circle ${stateClass}" onclick="handleNodeClick('${n.level}', ${n.lesson_num}, ${n.unlocked})">
                    ${icon} ${medalBadge} ${gemBadge}
                </div>
                <div class="node-title-label">Урок ${n.lesson_num} (${n.word_count} слов)</div>
            `;

            pathBox.appendChild(wrapper);
        });

        container.appendChild(pathBox);
    } catch (err) { console.error(err); }
}

function handleNodeClick(level, lessonNum, isUnlocked) {
    if (isUnlocked) {
        startWorkoutForLessonDynamic(level, lessonNum);
    } else {
        if (confirm(`Урок ${lessonNum} (${level}) закрыт.\n\nРазблокировать прямо сейчас за 100 💎?`)) {
            unlockLessonWithGems(level, lessonNum);
        }
    }
}

async function unlockLessonWithGems(level, lessonNum) {
    try {
        const res = await fetch('/api/courses/unlock-with-gems', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
            body: JSON.stringify({ level: level, lesson_num: lessonNum })
        });
        const data = await res.json();
        if (!res.ok) {
            showToast(data.detail || 'Недостаточно Алмазов!');
            return;
        }
        playSound('buy'); triggerConfetti();
        currentUser.gems_balance = data.gems_balance;
        currentUser.unlocked_lessons = data.unlocked_lessons;
        updateHeaderStats();
        showToast(`🎉 Урок ${lessonNum} разблокирован!`);
        fetchCoursesMap();
    } catch (err) { console.error(err); }
}

function selectCourseLevel(level) {
    selectedLevel = level;
    document.getElementById('lvlBtnB1').style.cssText = level === 'B1' ? 'width: auto; padding: 8px 18px;' : 'width: auto; padding: 8px 18px; background: var(--bg-card); color: var(--text-secondary); border: 1px solid var(--border-color);';
    document.getElementById('lvlBtnB2').style.cssText = level === 'B2' ? 'width: auto; padding: 8px 18px;' : 'width: auto; padding: 8px 18px; background: var(--bg-card); color: var(--text-secondary); border: 1px solid var(--border-color);';
    document.getElementById('lvlBtnC1').style.cssText = level === 'C1' ? 'width: auto; padding: 8px 18px;' : 'width: auto; padding: 8px 18px; background: var(--bg-card); color: var(--text-secondary); border: 1px solid var(--border-color);';
    fetchCoursesMap();
}

// ==================== WORKOUT FLOW ====================

async function startWorkout() {
    startWorkoutForLessonDynamic(selectedLevel, 1);
}

async function startWorkoutForLesson(lessonId) {
    startWorkoutForLessonDynamic(selectedLevel, lessonId);
}

async function startWorkoutForLessonDynamic(level, lessonNum) {
    if (currentUser.lives <= 0 && !currentUser.is_admin) {
        showToast('Пополните жизни (❤️) в магазине!');
        switchView('shop');
        return;
    }

    try {
        const res = await fetch(`/api/words/lesson-workout/${level}/${lessonNum}`, { headers: { 'Authorization': `Bearer ${token}` } });
        if (!res.ok) {
            const errData = await res.json().catch(() => ({}));
            showToast(`⚠️ Не удалось загрузить урок ${lessonNum} (${level}): ${errData.detail || 'Ошибка сервера. Попробуйте позже.'}`);
            return;
        }

        currentLessonData = await res.json();
        if (!currentLessonData.stages || currentLessonData.stages.length === 0 || !currentLessonData.all_words || currentLessonData.all_words.length === 0) {
            showToast('⚠️ Урок пуст — слова для этого урока ещё не загружены. Попробуйте другой урок.');
            return;
        }

        currentStageIndex = 0;
        currentStepIndex = 1;
        currentSubIndex = 0;
        isFinalTestActive = false;

        document.getElementById('questionContainer').style.display = 'block';
        document.getElementById('workoutCompletionContainer').style.display = 'none';
        switchView('quiz');
        renderStageStep();
        saveActiveSessionToCloud();
    } catch (err) {
        console.error(err);
        showToast('⚠️ Ошибка сети. Проверьте подключение и попробуйте снова.');
    }
}

function renderStageStep() {
    const stage = currentLessonData.stages[currentStageIndex];
    const words = stage.words;

    const container = document.getElementById('questionContainer');
    container.innerHTML = '';

    const workoutHeader = document.createElement('div');
    workoutHeader.className = 'workout-header-bar';
    workoutHeader.innerHTML = `
        <div>
            <div style="font-size: 11px; color: var(--primary); text-transform: uppercase;">${escapeHtml(currentLessonData.lesson_title)}</div>
            <div>Этап ${currentStageIndex + 1} из 4 • Слово ${currentSubIndex + 1} из ${words.length} в этапе</div>
        </div>
        <button class="btn-primary" style="width: auto; padding: 4px 10px; font-size: 12px; background: transparent; border: 1px solid var(--border-color);" onclick="confirmQuitQuiz()">✕ Выйти</button>
    `;

    const stepsBar = document.createElement('div');
    stepsBar.className = 'stage-steps-bar';
    stepsBar.innerHTML = `
        <div class="step-pill ${currentStepIndex === 1 ? 'active' : currentStepIndex > 1 ? 'completed' : ''}">1. Изучение</div>
        <div class="step-pill ${currentStepIndex === 2 ? 'active' : currentStepIndex > 2 ? 'completed' : ''}">2. Карточки</div>
        <div class="step-pill ${currentStepIndex === 3 ? 'active' : currentStepIndex > 3 ? 'completed' : ''}">3. Выбор</div>
        <div class="step-pill ${currentStepIndex === 4 ? 'active' : currentStepIndex > 4 ? 'completed' : ''}">4. Ввод</div>
        <div class="step-pill ${currentStepIndex === 5 ? 'active' : ''}">5. Аудио</div>
    `;

    container.appendChild(workoutHeader);
    container.appendChild(stepsBar);

    if (currentStepIndex === 1) renderStep1Study(container, words);
    else if (currentStepIndex === 2) renderStep2Cards(container, words);
    else if (currentStepIndex === 3) renderStep3Choice(container, words);
    else if (currentStepIndex === 4) renderStep4Input(container, words);
    else if (currentStepIndex === 5) renderStep5Audio(container, words);
}

function renderStep1Study(container, words) {
    const w = words[currentSubIndex];
    speakWord(w.word_en);

    const card = document.createElement('div');
    card.className = 'question-card';
    card.innerHTML = `
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
            <div style="font-size: 12px; font-weight: 700; color: var(--primary);">Шаг 1: Изучение слова (${currentSubIndex + 1}/${words.length})</div>
            <button class="btn-primary" style="width: auto; padding: 4px 10px; font-size: 12px; background: transparent; border: 1px solid var(--border-color);" onclick="toggleFavoriteWord(${w.id})">⭐ Избранное</button>
        </div>
        <div class="word-display">${w.word_en}</div>
        <div class="phonetic-display">${w.phonetic || ''}</div>
        <div style="font-size: 22px; font-weight: 800; color: var(--accent-green); text-align: center; margin: 14px 0;">${w.translation_ru}</div>
        <button class="btn-primary" style="max-width: 200px; margin: 14px auto 0 auto; display: block; background: var(--bg-main); border: 1px solid var(--border-color);" onclick="speakWord('${w.word_en}')">🔊 Озвучить</button>
        <button class="btn-primary" style="max-width: 240px; margin: 24px auto 0 auto; display: block;" onclick="nextSubStep1(${words.length})">Далее ➔</button>
    `;
    container.appendChild(card);
}

function nextSubStep1(total) {
    currentSubIndex++;
    if (currentSubIndex < total) renderStageStep();
    else { currentSubIndex = 0; currentStepIndex = 2; renderStageStep(); }
    saveActiveSessionToCloud();
}

function renderStep2Cards(container, words) {
    const w = words[currentSubIndex];
    const cardBox = document.createElement('div');
    cardBox.innerHTML = `
        <div style="text-align: center; font-size: 12px; font-weight: 700; color: var(--primary); margin-bottom: 8px;">Шаг 2: Переверните карточку (${currentSubIndex + 1}/${words.length})</div>
        <div class="flip-card" onclick="this.classList.toggle('flipped')">
            <div class="flip-card-inner">
                <div class="flip-card-front"><div style="font-size: 28px; font-weight: 800;">${w.word_en}</div></div>
                <div class="flip-card-back"><div style="font-size: 26px; font-weight: 800; color: var(--accent-green);">${w.translation_ru}</div></div>
            </div>
        </div>
        <button class="btn-primary" style="max-width: 240px; margin: 16px auto 0 auto; display: block;" onclick="nextSubStep2(${words.length})">Помню слово ➔</button>
    `;
    container.appendChild(cardBox);
}

function nextSubStep2(total) {
    currentSubIndex++;
    if (currentSubIndex < total) renderStageStep();
    else { currentSubIndex = 0; currentStepIndex = 3; renderStageStep(); }
    saveActiveSessionToCloud();
}

function renderStep3Choice(container, words) {
    const w = words[currentSubIndex];
    const allTrans = currentLessonData.all_words.map(x => x.translation_ru);
    const correct = w.translation_ru;
    const distractors = allTrans.filter(x => x !== correct).slice(0, 3);
    const options = [correct, ...distractors].sort(() => Math.random() - 0.5);

    const card = document.createElement('div');
    card.className = 'question-card';
    card.innerHTML = `
        <div style="font-size: 12px; font-weight: 700; color: var(--primary); margin-bottom: 8px;">Шаг 3: Выберите перевод (${currentSubIndex + 1}/${words.length})</div>
        <div class="word-display">${w.word_en}</div>
    `;

    const grid = document.createElement('div');
    grid.className = 'options-grid';

    options.forEach(opt => {
        const btn = document.createElement('div');
        btn.className = 'option-card';
        btn.innerText = opt;
        btn.onclick = () => {
            const isCorrect = opt.trim() === correct.trim();
            if (isCorrect) {
                playSound('correct');
            } else {
                playSound('wrong');
                logWordErrorToCloud(w.id);
            }
            btn.classList.add(isCorrect ? 'correct' : 'wrong');
            setTimeout(() => nextSubStep3(words.length), 800);
        };
        grid.appendChild(btn);
    });

    container.appendChild(card);
    container.appendChild(grid);
}

function nextSubStep3(total) {
    currentSubIndex++;
    if (currentSubIndex < total) renderStageStep();
    else { currentSubIndex = 0; currentStepIndex = 4; renderStageStep(); }
    saveActiveSessionToCloud();
}

function renderStep4Input(container, words) {
    const w = words[currentSubIndex];
    const card = document.createElement('div');
    card.className = 'question-card';
    card.innerHTML = `
        <div style="font-size: 12px; font-weight: 700; color: var(--primary); margin-bottom: 8px;">Шаг 4: Введите перевод (${currentSubIndex + 1}/${words.length})</div>
        <div class="word-display">${w.word_en}</div>
        <div style="margin-top: 16px;">
            <input type="text" id="step4Input" class="input-field" placeholder="Введите перевод..." style="max-width: 320px; text-align: center; margin: 0 auto; display: block;">
            <button class="btn-primary" style="max-width: 200px; margin: 14px auto 0 auto;" onclick="checkStep4Input('${w.translation_ru}', ${w.id}, ${words.length})">Проверить</button>
        </div>
    `;
    container.appendChild(card);
}

function checkStep4Input(correct, wordId, total) {
    const val = document.getElementById('step4Input').value.trim().toLowerCase();
    const isCorrect = val === correct.trim().toLowerCase() || correct.trim().toLowerCase().includes(val);
    if (isCorrect) {
        playSound('correct');
    } else {
        playSound('wrong');
        logWordErrorToCloud(wordId);
    }
    setTimeout(() => nextSubStep4(total), 800);
}

function nextSubStep4(total) {
    currentSubIndex++;
    if (currentSubIndex < total) renderStageStep();
    else { currentSubIndex = 0; currentStepIndex = 5; renderStageStep(); }
    saveActiveSessionToCloud();
}

function renderStep5Audio(container, words) {
    const w = words[currentSubIndex];
    speakWord(w.word_en);

    const allTrans = currentLessonData.all_words.map(x => x.translation_ru);
    const correct = w.translation_ru;
    const distractors = allTrans.filter(x => x !== correct).slice(0, 3);
    const options = [correct, ...distractors].sort(() => Math.random() - 0.5);

    const card = document.createElement('div');
    card.className = 'question-card';
    card.innerHTML = `
        <div style="font-size: 12px; font-weight: 700; color: var(--primary); margin-bottom: 8px;">Шаг 5: Прослушайте и выберите перевод (${currentSubIndex + 1}/${words.length})</div>
        <button class="btn-primary" style="max-width: 200px; margin: 16px auto; display: block; background: var(--bg-main); border: 1px solid var(--border-color);" onclick="speakWord('${w.word_en}')">🔊 Прослушать</button>
    `;

    const grid = document.createElement('div');
    grid.className = 'options-grid';

    options.forEach(opt => {
        const btn = document.createElement('div');
        btn.className = 'option-card';
        btn.innerText = opt;
        btn.onclick = () => {
            const isCorrect = opt.trim() === correct.trim();
            if (isCorrect) {
                playSound('correct');
            } else {
                playSound('wrong');
                logWordErrorToCloud(w.id);
            }
            btn.classList.add(isCorrect ? 'correct' : 'wrong');
            setTimeout(() => nextSubStep5(words.length), 800);
        };
        grid.appendChild(btn);
    });

    container.appendChild(card);
    container.appendChild(grid);
}

function nextSubStep5(total) {
    currentSubIndex++;
    if (currentSubIndex < total) renderStageStep();
    else {
        currentSubIndex = 0; currentStepIndex = 1; currentStageIndex++;
        if (currentStageIndex < 4) {
            showToast(`🎉 Этап ${currentStageIndex} пройден! Переход к Этапу ${currentStageIndex + 1}`);
            renderStageStep();
        } else {
            startFinalTest();
        }
    }
    saveActiveSessionToCloud();
}

// ==================== FINAL TEST & COMPLETION SCREEN ====================

function startFinalTest() {
    isFinalTestActive = true;
    finalTestAnswers = [];
    finalTestIndex = 0;
    finalTestQuestions = [...currentLessonData.all_words].sort(() => Math.random() - 0.5);
    showToast(`🎓 Запуск Финального теста (${finalTestQuestions.length} слов)...`);
    renderFinalTestQuestion();
}

function renderFinalTestQuestion() {
    const w = finalTestQuestions[finalTestIndex];
    const container = document.getElementById('questionContainer');
    container.innerHTML = '';

    const allTrans = currentLessonData.all_words.map(x => x.translation_ru);
    const correct = w.translation_ru;
    const distractors = allTrans.filter(x => x !== correct).slice(0, 3);
    const options = [correct, ...distractors].sort(() => Math.random() - 0.5);

    const banner = document.createElement('div');
    banner.style.cssText = 'padding: 12px 18px; background: var(--bg-card); border: 1px solid var(--gold-color); border-radius: var(--radius-md); font-weight: 800; font-size: 15px; color: var(--gold-color); margin-bottom: 16px; text-align: center;';
    banner.innerText = `🏆 ФИНАЛЬНЫЙ ТЕСТ (${finalTestIndex + 1}/${finalTestQuestions.length})`;

    const card = document.createElement('div');
    card.className = 'question-card';
    card.innerHTML = `<div class="word-display">${w.word_en}</div><div class="phonetic-display">${w.phonetic || ''}</div>`;

    const grid = document.createElement('div');
    grid.className = 'options-grid';

    options.forEach(opt => {
        const btn = document.createElement('div');
        btn.className = 'option-card';
        btn.innerText = opt;
        btn.onclick = () => handleFinalTestAnswer(w.id, opt.trim() === correct.trim(), btn);
        grid.appendChild(btn);
    });

    container.appendChild(banner);
    container.appendChild(card);
    container.appendChild(grid);
}

function handleFinalTestAnswer(wordId, isCorrect, btnEl) {
    if (isCorrect) {
        playSound('correct'); btnEl.classList.add('correct');
    } else {
        playSound('wrong'); btnEl.classList.add('wrong');
        logWordErrorToCloud(wordId);
    }

    finalTestAnswers.push({ word_id: wordId, user_answer: '', is_correct: isCorrect });
    setTimeout(() => {
        finalTestIndex++;
        if (finalTestIndex < finalTestQuestions.length) renderFinalTestQuestion();
        else submitFinalTestResults();
    }, 800);
}

async function submitFinalTestResults() {
    try {
        const res = await fetch('/api/words/submit-final-test', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
            body: JSON.stringify({
                level: currentLessonData.level,
                lesson_num: currentLessonData.lesson_num,
                answers: finalTestAnswers
            })
        });
        if (!res.ok) return;

        const data = await res.json();
        currentUser.gems_balance = data.new_gems_balance;
        currentUser.streak_count = data.streak_count;
        currentUser.lives = data.lives_remaining;
        updateHeaderStats();
        clearApiCache();
        clearActiveCloudSession();

        document.getElementById('questionContainer').style.display = 'none';
        document.getElementById('workoutCompletionContainer').style.display = 'block';

        const medalDisplay = document.getElementById('compMedalIcon');
        const compTitle = document.getElementById('compTitle');

        if (data.medal === 'gold') {
            medalDisplay.innerText = '🥇'; compTitle.innerText = 'Золотая медаль! (90–100%)';
            playSound('levelup'); triggerConfetti();
        } else if (data.medal === 'silver') {
            medalDisplay.innerText = '🥈'; compTitle.innerText = 'Серебряная медаль! (75–89%)';
            playSound('levelup'); triggerConfetti();
        } else if (data.medal === 'bronze') {
            medalDisplay.innerText = '🥉'; compTitle.innerText = 'Бронзовая медаль! (60–74%)';
            playSound('correct');
        } else {
            medalDisplay.innerText = '❌'; compTitle.innerText = 'Урок не сдан (<60%)';
            playSound('wrong');
        }

        document.getElementById('compXpPill').innerText = `+${data.xp_earned} XP`;
        document.getElementById('compGemsPill').innerText = `+${data.gems_earned} 💎`;
        document.getElementById('compCorrectCount').innerText = `${data.correct_count} / ${data.total_questions}`;
        document.getElementById('compErrorCount').innerText = `${data.total_questions - data.correct_count}`;
        document.getElementById('compAccuracyPct').innerText = `${data.score_percent}%`;

        fetchCoursesMap();

    } catch (err) { console.error(err); }
}

async function startAdaptiveReview() {
    startSRSTestWorkout(1);
}

function confirmQuitQuiz() { if (confirm('Выйти из урока?')) switchView('home'); }
function finishQuiz() { switchView('courses'); }

function speakWord(text) {
    if ('speechSynthesis' in window) {
        window.speechSynthesis.cancel();
        const utterance = new SpeechSynthesisUtterance(text);
        utterance.lang = 'en-US';
        utterance.rate = 0.9;
        window.speechSynthesis.speak(utterance);
    }
}

// ==================== EXTENDED 8-CATEGORY COSMETICS SHOP ====================

const SHOP_CATALOG = {
    themes: [
        { id: 'notion_dark', title: 'Notion Dark', icon: '🎨', cost: 0 },
        { id: 'linear_neon', title: 'Linear Neon', icon: '🩵', cost: 100 },
        { id: 'academic_gold', title: 'Academic Gold', icon: '👑', cost: 200 }
    ],
    avatars: [
        { id: 'cat', title: 'Кот Самурай', icon: '🐱', cost: 0 },
        { id: 'panda', title: 'Панда Гуру', icon: '🐼', cost: 100 },
        { id: 'samurai', title: 'Самурай', icon: '🥷', cost: 150 },
        { id: 'astronaut', title: 'Астронавт', icon: '👨‍🚀', cost: 200 },
        { id: 'dragon', title: 'Дракон', icon: '🐲', cost: 250 }
    ],
    borders: [
        { id: 'default', title: 'Стандартная', icon: '⚪', cost: 0 },
        { id: 'bronze', title: 'Бронзовый рант', icon: '🤎', cost: 75 },
        { id: 'neon', title: 'Неоновое свечение', icon: '🩵', cost: 150 },
        { id: 'galaxy', title: 'Галактика', icon: '💜', cost: 250 }
    ],
    badges: [
        { id: 'novice', title: 'Новичок', icon: '🌱', cost: 0 },
        { id: 'scholar', title: 'Эрудит', icon: '🎓', cost: 100 },
        { id: 'master', title: 'Мастер слов', icon: '⚡', cost: 200 },
        { id: 'academic', title: 'Академик', icon: '🏛️', cost: 300 }
    ],
    pets: [
        { id: 'none', title: 'Без питомца', icon: '🚫', cost: 0 },
        { id: 'doge', title: 'Верный Доге', icon: '🐕', cost: 100 },
        { id: 'dragon', title: 'Дракончик', icon: '🐉', cost: 200 },
        { id: 'owl', title: 'Сова Мудрости', icon: '🦉', cost: 150 },
        { id: 'fox', title: 'Лисичка', icon: '🦊', cost: 180 }
    ],
    animations: [
        { id: 'burst', title: 'Звёздный всплеск', icon: '💥', cost: 120 },
        { id: 'victory', title: 'Салют Победы', icon: '🎆', cost: 200 },
        { id: 'sparks', title: 'Искры', icon: '✨', cost: 150 }
    ],
    effects: [
        { id: 'pulse', title: 'Неоновый пульс', icon: '🔮', cost: 150 },
        { id: 'shine', title: 'Золотое сияние', icon: '🌟', cost: 220 }
    ],
    backgrounds: [
        { id: 'space', title: 'Космос', icon: '🌌', cost: 180 },
        { id: 'acropolis', title: 'Акрополь', icon: '🏛️', cost: 250 },
        { id: 'cyberpunk', title: 'Киберпанк', icon: '🏙️', cost: 300 }
    ]
};

function renderCosmeticsShop() {
    renderShopCategory('themesShopGrid', SHOP_CATALOG.themes, 'theme');
    renderShopCategory('avatarsShopGrid', SHOP_CATALOG.avatars, 'avatar');
    renderShopCategory('bordersShopGrid', SHOP_CATALOG.borders, 'border');
    renderShopCategory('badgesShopGrid', SHOP_CATALOG.badges, 'badge');
    renderShopCategory('petsShopGrid', SHOP_CATALOG.pets, 'pet');
    renderShopCategory('animShopGrid', SHOP_CATALOG.animations, 'animation');
    renderShopCategory('effectsShopGrid', SHOP_CATALOG.effects, 'effect');
    renderShopCategory('bgShopGrid', SHOP_CATALOG.backgrounds, 'background');
}

function renderShopCategory(containerId, items, type) {
    const container = document.getElementById(containerId);
    if (!container) return;
    container.innerHTML = '';
    const unlocked = currentUser.unlocked_items.split(',');

    items.forEach(it => {
        const isUnlocked = unlocked.includes(it.id) || it.cost === 0 || currentUser.is_admin;
        const isEquipped = (type === 'avatar' && currentUser.avatar_id === it.id) ||
                           (type === 'border' && currentUser.border_id === it.id) ||
                           (type === 'badge' && currentUser.badge_id === it.id) ||
                           (type === 'pet' && currentUser.pet_id === it.id);

        const card = document.createElement('div');
        card.className = 'shop-item-card';
        card.innerHTML = `
            <div class="shop-item-icon">${it.icon}</div>
            <div class="shop-item-title">${it.title}</div>
            <div class="shop-item-price">${it.cost === 0 ? 'Бесплатно' : `${it.cost} 💎`}</div>
            <button class="btn-primary" style="padding: 8px; font-size: 13px;">
                ${isEquipped ? 'Надето ✓' : isUnlocked ? 'Надеть' : 'Купить'}
            </button>
        `;

        const btn = card.querySelector('button');
        if (isEquipped) btn.disabled = true;
        else if (isUnlocked) btn.onclick = () => equipCosmetic(type, it.id);
        else btn.onclick = () => buyCosmetic(type, it.id, it.cost);

        container.appendChild(card);
    });
}

async function buyCosmetic(type, id, cost) {
    try {
        const res = await fetch('/api/shop/buy-cosmetic', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
            body: JSON.stringify({ item_type: type, item_id: id, cost: cost })
        });
        const data = await res.json();
        if (!res.ok) { showToast(data.detail || 'Недостаточно Алмазов!'); return; }

        playSound('buy');
        currentUser = data;
        updateHeaderStats();
        renderCosmeticsShop();
        showToast('Предмет куплен!');
    } catch (err) { console.error(err); }
}

async function equipCosmetic(type, id) {
    try {
        const res = await fetch('/api/users/equip-cosmetic', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
            body: JSON.stringify({ item_type: type, item_id: id })
        });
        if (!res.ok) return;

        currentUser = await res.json();
        updateHeaderStats();
        renderCosmeticsShop();
        if (document.getElementById('profileView').classList.contains('active')) {
            renderProfileView();
        }
        showToast('Предмет надет!');
    } catch (err) { console.error(err); }
}

async function buyLives() {
    try {
        const res = await fetch('/api/shop/buy-lives', { method: 'POST', headers: { 'Authorization': `Bearer ${token}` } });
        const data = await res.json();
        if (!res.ok) { showToast(data.detail || 'Ошибка.'); return; }

        playSound('buy');
        currentUser = data;
        updateHeaderStats();
        showToast('Жизни восстановлены (5 ❤️)!');
    } catch (err) { console.error(err); }
}

async function buyFreeze() {
    try {
        const res = await fetch('/api/shop/buy-freeze', { method: 'POST', headers: { 'Authorization': `Bearer ${token}` } });
        const data = await res.json();
        if (data.success) {
            playSound('buy');
            currentUser.gems_balance = data.gems_balance;
            currentUser.streak_freeze_active = data.streak_freeze_active;
            updateHeaderStats();
        }
        showToast(data.message);
    } catch (err) { console.error(err); }
}

// ==================== LEAGUES & SEASON TIMER ====================

async function fetchLeagues() {
    try {
        const res = await fetch('/api/leagues', { headers: { 'Authorization': `Bearer ${token}` } });
        if (!res.ok) return;
        const data = await res.json();
        
        document.getElementById('leagueTitleDisplay').innerText = `🏆 ${data.league_name}`;
        document.getElementById('leagueTimerText').innerText = `⏳ До конца сезона: ${data.season_time_remaining}`;

        const container = document.getElementById('leagueListContainer');
        container.innerHTML = '';

        data.competitors.forEach(c => {
            const item = document.createElement('div');
            let zoneClass = '';
            if (c.rank <= 3) zoneClass = 'zone-promo';
            else if (c.rank >= 9) zoneClass = 'zone-demo';

            const compUserObj = {
                username: c.username,
                avatar_id: c.avatar_id,
                border_id: c.border_id,
                badge_id: c.is_user ? (currentUser ? currentUser.badge_id : 'none') : 'none',
                pet_id: c.is_user ? (currentUser ? currentUser.pet_id : 'none') : 'none'
            };

            item.className = `leader-item ${zoneClass} ${c.is_user ? 'top-1' : ''}`;
            item.innerHTML = `
                <div class="leader-left">
                    <div class="leader-rank">${c.rank}</div>
                    ${renderUserCosmeticAvatarHTML(compUserObj, 36)}
                    <div class="leader-name">${escapeHtml(c.username)} ${c.is_user ? '(Вы)' : ''}</div>
                </div>
                <div class="leader-right">
                    <span style="color: var(--accent-xp); font-weight: 700;">⭐ ${c.weekly_xp} XP</span>
                </div>
            `;
            container.appendChild(item);
        });
    } catch (err) { console.error(err); }
}

// ==================== PROFILE & COSMETICS DISPLAY (REQ 1) ====================

async function renderProfileView() {
    if (!currentUser) return;
    document.getElementById('profileUsername').innerText = currentUser.username;
    document.getElementById('profLevel').innerText = currentUser.level;
    document.getElementById('profXp').innerText = currentUser.xp;
    document.getElementById('profFavCourse').innerText = currentUser.favorite_course || 'B1';

    // Render Full Cosmetic Frame (Avatar + Border + Badge + Pet)
    const avatarBox = document.getElementById('profileAvatarContainer');
    if (avatarBox) {
        avatarBox.innerHTML = renderUserCosmeticAvatarHTML(currentUser, 64);
    }

    fetchProfileStatsSummary();
    fetchFriendsList();
    fetchFavoriteWords();
    fetchDifficultWords();
    fetchProfileAchievements();
}

async function fetchProfileStatsSummary() {
    try {
        const res = await fetch('/api/stats/summary', { headers: { 'Authorization': `Bearer ${token}` } });
        if (!res.ok) return;
        const data = await res.json();
        document.getElementById('profStatWords').innerText = data.words_practiced;
        document.getElementById('profStatLessons').innerText = data.completed_lessons;
        document.getElementById('profStatStreak').innerText = data.streak_count;
    } catch (err) { console.error(err); }
}

async function fetchFavoriteWords() {
    const container = document.getElementById('favoriteWordsList');
    if (!container) return;
    container.innerHTML = '<p style="color: var(--text-muted); font-size: 13px;">Загрузка избранных слов...</p>';

    try {
        const res = await fetch('/api/favorites', { headers: { 'Authorization': `Bearer ${token}` } });
        if (!res.ok) return;
        const words = await res.json();
        container.innerHTML = '';

        if (words.length === 0) {
            container.innerHTML = '<p style="color: var(--text-secondary); font-size: 13px;">У вас пока нет избранных слов. Нажмите ⭐ во время урока!</p>';
            return;
        }

        words.forEach(w => {
            const item = document.createElement('div');
            item.style.cssText = 'display: flex; justify-content: space-between; align-items: center; padding: 10px 14px; background: var(--bg-main); border: 1px solid var(--border-color); border-radius: var(--radius-sm); font-size: 13px; margin-bottom: 6px;';
            item.innerHTML = `
                <div>
                    <strong>${escapeHtml(w.word_en)}</strong> — ${escapeHtml(w.translation_ru)}
                    <span style="font-size: 11px; color: var(--primary); margin-left: 6px;">(${w.level})</span>
                </div>
                <button class="btn-primary" style="padding: 4px 10px; font-size: 11px; background: transparent; border: 1px solid var(--border-color);" onclick="toggleFavoriteWord(${w.id})">⭐ Удалить</button>
            `;
            container.appendChild(item);
        });
    } catch (err) { console.error(err); }
}

async function toggleFavoriteWord(wordId) {
    try {
        const res = await fetch('/api/favorites/toggle', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
            body: JSON.stringify({ word_id: wordId })
        });
        if (!res.ok) return;
        const data = await res.json();
        showToast(data.is_favorite ? 'Слово добавлено в Избранное! ⭐' : 'Слово удалено из Избранного.');
        fetchFavoriteWords();
    } catch (err) { console.error(err); }
}

async function fetchProfileAchievements() {
    const grid = document.getElementById('profileAchievementsGrid');
    if (!grid) return;
    grid.innerHTML = '<p style="color: var(--text-muted); font-size: 13px;">Загрузка достижений...</p>';

    try {
        const res = await fetch('/api/achievements', { headers: { 'Authorization': `Bearer ${token}` } });
        if (!res.ok) return;

        const achievements = await res.json();
        grid.innerHTML = '';

        achievements.forEach(ach => {
            const card = document.createElement('div');
            card.style.cssText = `background: var(--bg-main); border: 1px solid var(--border-color); border-radius: var(--radius-md); padding: 14px; display: flex; align-items: center; gap: 14px; opacity: ${ach.unlocked ? 1 : 0.65}; position: relative;`;
            
            let statusBadge = ach.unlocked
                ? '<span style="color: var(--accent-green); font-weight: 800; font-size: 16px;">✓</span>'
                : `<span style="font-size: 11px; font-weight: 700; color: var(--text-muted);">${ach.progress_str}</span>`;

            card.innerHTML = `
                <div style="font-size: 32px; flex-shrink: 0;">${ach.icon}</div>
                <div style="flex: 1;">
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 2px;">
                        <strong style="font-size: 14px;">${escapeHtml(ach.title)}</strong>
                        ${statusBadge}
                    </div>
                    <div style="font-size: 12px; color: var(--text-secondary); margin-bottom: 6px;">${escapeHtml(ach.description)}</div>
                    <div class="progress-bar-container" style="height: 6px;">
                        <div class="progress-bar-fill" style="width: ${ach.progress_pct}%; background: ${ach.unlocked ? 'var(--accent-green)' : 'var(--primary)'};"></div>
                    </div>
                </div>
            `;
            grid.appendChild(card);
        });
    } catch (err) { console.error(err); }
}

async function fetchDifficultWords() {
    const list = document.getElementById('srsDifficultWordsList');
    if (!list) return;
    list.innerHTML = '<p style="color: var(--text-muted); font-size: 13px;">Загрузка списка сложных слов...</p>';

    try {
        const res = await fetch('/api/adaptive/difficult-words', { headers: { 'Authorization': `Bearer ${token}` } });
        if (!res.ok) return;
        const words = await res.json();
        list.innerHTML = '';

        if (words.length === 0) {
            list.innerHTML = '<p style="color: var(--accent-green); font-size: 13px; font-weight: 600;">У вас нет нерешённых ошибок! Все слова освоены 🎉</p>';
            return;
        }

        const stageLabels = { 1: '1 день', 2: '3 дня', 3: '7 дней', 4: '14 дней', 5: '30 дней', 6: '90 дней' };

        words.forEach(w => {
            const item = document.createElement('div');
            item.style.cssText = 'display: flex; justify-content: space-between; align-items: center; padding: 10px 14px; background: var(--bg-main); border: 1px solid var(--border-color); border-radius: var(--radius-sm); font-size: 13px; margin-bottom: 6px;';
            item.innerHTML = `
                <div>
                    <strong>${escapeHtml(w.word_en)}</strong> — ${escapeHtml(w.translation_ru)}
                    <div style="font-size: 11px; color: var(--text-muted); margin-top: 2px;">Счётчик ошибок: <strong style="color: var(--accent-red);">${w.error_count}</strong> • Подряд: ${w.consecutive_correct}</div>
                </div>
                <div style="display: flex; align-items: center; gap: 8px;">
                    <span style="font-size: 11px; font-weight: 600; color: #a855f7;">Интервал: ${stageLabels[w.interval_stage] || '1 день'}</span>
                    <button class="btn-primary" style="padding: 4px 10px; font-size: 11px;" onclick="submitSpacedReview(${w.id}, true)">Знаю ✓</button>
                    <button class="btn-primary" style="padding: 4px 10px; font-size: 11px; background: var(--accent-red); border-color: var(--accent-red);" onclick="submitSpacedReview(${w.id}, false)">Ошибка ✗</button>
                </div>
            `;
            list.appendChild(item);
        });
    } catch (err) { console.error(err); }
}

async function submitSpacedReview(wordId, isCorrect) {
    try {
        const res = await fetch('/api/adaptive/submit-review', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
            body: JSON.stringify({ word_id: wordId, is_correct: isCorrect })
        });

        if (!res.ok) return;

        const data = await res.json();
        if (data.is_learned) {
            playSound('levelup');
            showToast('🎉 Слово освоено и удалено из сложных слов!');
        } else if (isCorrect) {
            playSound('correct');
            showToast(`Правильно! Интервал увеличен до ${data.next_review_interval} дн.`);
        } else {
            playSound('wrong');
            showToast('Ошибка! Интервал сброшен до 1 дня.');
        }

        fetchSRSHubData();
    } catch (err) { console.error(err); }
}

async function fetchFriendsList() {
    const container = document.getElementById('friendsListContainer');
    if (!container) return;
    container.innerHTML = '<p style="color: var(--text-muted); font-size: 13px;">Загрузка списка друзей...</p>';

    try {
        const res = await fetch('/api/social/friends', { headers: { 'Authorization': `Bearer ${token}` } });
        if (!res.ok) return;
        const friends = await res.json();
        container.innerHTML = '';

        if (friends.length === 0) {
            container.innerHTML = '<p style="color: var(--text-secondary); font-size: 13px;">У вас пока нет друзей в академии. Нажмите «+ Добавить друга»!</p>';
            return;
        }

        friends.forEach(f => {
            const item = document.createElement('div');
            item.style.cssText = 'display: flex; justify-content: space-between; align-items: center; padding: 10px 14px; background: var(--bg-main); border: 1px solid var(--border-color); border-radius: var(--radius-sm); font-size: 13px;';
            item.innerHTML = `
                <div style="display: flex; align-items: center; gap: 10px;">
                    ${renderUserCosmeticAvatarHTML(f, 36)}
                    <div>
                        <strong>${escapeHtml(f.username)}</strong>
                        <div style="font-size: 11px; color: var(--accent-green);">🟢 В сети • Уровень ${f.level}</div>
                    </div>
                </div>
                <button class="btn-primary" style="padding: 4px 10px; font-size: 11px; width: auto;" onclick="openFriendChat('${escapeHtml(f.username)}', ${f.id})">💬 Чат</button>
            `;
            container.appendChild(item);
        });
    } catch (err) { console.error(err); }
}

async function promptAddFriend() {
    const friendName = prompt('Введите имя пользователя вашего друга:');
    if (!friendName) return;

    try {
        const res = await fetch('/api/social/add-friend', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
            body: JSON.stringify({ friend_username: friendName })
        });
        const data = await res.json();
        if (!res.ok) { showToast(data.detail || 'Ошибка.'); return; }
        showToast(data.message);
        fetchFriendsList();
    } catch (err) { console.error(err); }
}

function openFriendChat(friendName, friendId) {
    const text = prompt(`💬 Сообщение для ${friendName}:`);
    if (!text) return;

    fetch('/api/social/send-message', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
        body: JSON.stringify({ receiver_id: friendId, text: text })
    }).then(res => res.json()).then(data => {
        showToast(`Сообщение отправлено ${friendName}!`);
    });
}

function showToast(message) {
    const container = document.getElementById('toastContainer');
    const toast = document.createElement('div');
    toast.className = 'toast';
    toast.innerText = message;
    container.appendChild(toast);
    setTimeout(() => { toast.remove(); }, 3200);
}

function escapeHtml(str) {
    return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#039;");
}

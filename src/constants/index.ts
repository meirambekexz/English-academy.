/**
 * English Academy - System Constants & Exam Catalog
 */

export const EXAM_SUITES = [
    { id: 'ielts_academic', title: 'IELTS Academic Prep', category: 'IELTS', description: 'Band 7.5+ High-Frequency Vocabulary & Writing Modules', total_modules: 36, target_score: 'Band 7.5+', icon: '🇬🇧' },
    { id: 'sat_digital', title: 'SAT Digital Reading & Writing', category: 'SAT', description: 'Advanced SAT Words, Context Inferences & Math Terminology', total_modules: 40, target_score: '1500+', icon: '🇺🇸' },
    { id: 'toefl_ibt', title: 'TOEFL iBT Mastery', category: 'TOEFL', description: 'Academic Speaking, Listening & Integrated Essay Terms', total_modules: 32, target_score: '105+', icon: '🎓' },
    { id: 'ap_english_lit', title: 'AP English Literature', category: 'AP_ENGLISH', description: 'Rhetorical Devices, Literary Analysis & Essays', total_modules: 24, target_score: 'Score 5', icon: '📖' },
    { id: 'ap_calculus_bc', title: 'AP Calculus BC', category: 'AP_CALCULUS', description: 'Limits, Derivatives, Integrals & Series Vocabulary', total_modules: 30, target_score: 'Score 5', icon: '📐' },
    { id: 'ap_statistics', title: 'AP Statistics', category: 'AP_STATISTICS', description: 'Probability, Distributions, Confidence Intervals & Hypotheses', total_modules: 28, target_score: 'Score 5', icon: '📊' }
];

export const SYSTEM_LEAGUES = {
    1: 'Бронзовая Лига',
    2: 'Серебряная Лига',
    3: 'Золотая Лига',
    4: 'Платиновая Лига',
    5: 'Алмазная Лига'
};

export const INTERVAL_MAP: Record<number, number> = {
    1: 1,
    2: 3,
    3: 7,
    4: 14,
    5: 30
};

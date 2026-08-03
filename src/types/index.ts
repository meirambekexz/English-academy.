/**
 * English Academy - Global TypeScript Definitions
 * Enterprise EdTech Architecture (Clean Architecture Pattern)
 */

export interface User {
    id: number;
    username: string;
    streak_count: number;
    gems_balance: number;
    streak_freeze_active: boolean;
    last_active_date?: string;
    xp: number;
    level: number;
    lives: number;
    current_league: number;
    favorite_course?: string;
    avatar_id: string;
    border_id: string;
    badge_id: string;
    pet_id: string;
    unlocked_items: string;
}

export interface TokenPair {
    access_token: string;
    refresh_token: string;
    token_type: string;
}

export type ExamCategory = 'IELTS' | 'SAT' | 'TOEFL' | 'AP_ENGLISH' | 'AP_CALCULUS' | 'AP_STATISTICS' | 'GENERAL_VOCAB';

export interface ExamSuite {
    id: string;
    title: string;
    category: ExamCategory;
    description: string;
    total_modules: number;
    target_score: string;
    icon: string;
}

export interface AITutorMessage {
    id: string;
    sender: 'user' | 'ai_tutor';
    text: string;
    timestamp: string;
    grammar_corrections?: string[];
}

export interface FriendUser {
    id: number;
    username: string;
    avatar_id: string;
    border_id: string;
    level: number;
    is_online: boolean;
}

export interface ChatMessage {
    id: number;
    sender_id: number;
    receiver_id: number;
    text: string;
    timestamp: string;
}

export interface PvPDuelMatch {
    id: string;
    player1_name: string;
    player2_name: string;
    player1_score: number;
    player2_score: number;
    winner_name?: string;
    status: 'matchmaking' | 'active' | 'completed';
    topic: string;
}

export interface Word {
    id: number;
    word_en: string;
    translation_ru: string;
    phonetic?: string;
    level: string;
    example_sentence?: string;
}

export interface DailyQuest {
    id: number;
    title: string;
    description: string;
    progress: number;
    target_count: number;
    gem_reward: number;
    xp_reward: number;
    completed: boolean;
    claimed: boolean;
}

export interface Achievement {
    id: number;
    title: string;
    description: str;
    icon: string;
    gem_reward: number;
    unlocked: boolean;
    progress_str: string;
    progress_pct: number;
}

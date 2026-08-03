from pydantic import BaseModel, Field
from typing import List, Optional, Any

# Auth & Token Schemas
class UserRegister(BaseModel):
    username: str = Field(..., min_length=3, max_length=30)
    password: str = Field(..., min_length=6)

class UserLogin(BaseModel):
    username: str
    password: str

class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str

class RefreshTokenRequest(BaseModel):
    refresh_token: str

class UserResponse(BaseModel):
    id: int
    username: str
    streak_count: int
    gems_balance: int
    streak_freeze_active: bool
    last_active_date: Optional[str] = None
    
    xp: int
    level: int
    lives: int
    current_league: int
    favorite_course: Optional[str] = "B1"
    is_admin: bool = False
    placement_completed: bool = False
    unlocked_lessons: str = "B1:1,B2:1,C1:1"
    
    avatar_id: str
    border_id: str
    badge_id: str
    pet_id: str
    unlocked_items: str

    class Config:
        from_attributes = True

# Cloud Save & Resume Schemas
class CloudSaveRequest(BaseModel):
    level_code: str
    lesson_num: int
    stage_index: int = 0
    step_index: int = 1
    sub_index: int = 0
    correct_count: int = 0
    incorrect_count: int = 0
    lives_remaining: int = 5
    progress_percent: float = 0.0

class ActiveSessionResponse(BaseModel):
    has_active_session: bool
    level_code: Optional[str] = None
    lesson_num: Optional[int] = None
    lesson_title: Optional[str] = None
    stage_index: int = 0
    step_index: int = 1
    sub_index: int = 0
    correct_count: int = 0
    incorrect_count: int = 0
    lives_remaining: int = 5
    progress_percent: float = 0.0

# Dynamic Course Map Schemas
class DynamicMapNodeSchema(BaseModel):
    lesson_num: int
    level: str
    word_count: int
    completed: bool
    unlocked: bool
    is_current: bool
    medal: Optional[str] = None

class DynamicMapResponse(BaseModel):
    level: str
    total_words: int
    total_lessons: int
    nodes: List[DynamicMapNodeSchema]

class UnlockWithGemsRequest(BaseModel):
    level: str
    lesson_num: int

class UnlockWithGemsResponse(BaseModel):
    success: bool
    message: str
    gems_balance: int
    unlocked_lessons: str

# Placement Test Schemas
class PlacementQuestionSchema(BaseModel):
    id: int
    word_en: str
    phonetic: Optional[str] = None
    level: str
    options: List[str]

class PlacementSubmitRequest(BaseModel):
    answers: List[dict]

class PlacementSubmitResponse(BaseModel):
    recommended_level: str
    b1_score_pct: float
    b2_score_pct: float
    unlocked_course: str
    message: str

# Social Friends & Chat Schemas
class AddFriendRequest(BaseModel):
    friend_username: str

class FriendUserSchema(BaseModel):
    id: int
    username: str
    avatar_id: str
    border_id: str
    level: int
    is_online: bool

class SendChatMessageRequest(BaseModel):
    receiver_id: int
    text: str

class ChatMessageSchema(BaseModel):
    id: int
    sender_id: int
    receiver_id: int
    text: str
    timestamp: str

# Favorite Words
class FavoriteWordSchema(BaseModel):
    id: int
    word_en: str
    translation_ru: str
    phonetic: Optional[str] = None
    level: str

class ToggleFavoriteRequest(BaseModel):
    word_id: int

# Statistics Schemas
class CourseCompletionMetric(BaseModel):
    b1_percent: float
    b2_percent: float
    c1_percent: float

class DailyActivityPoint(BaseModel):
    date: str
    xp: int
    words: int

class StatsSummaryResponse(BaseModel):
    words_practiced: int
    completed_lessons: int
    completed_tests: int
    accuracy_percent: float
    avg_response_time_sec: float
    streak_count: int
    total_xp: int
    course_completion: CourseCompletionMetric
    activity_timeline: List[DailyActivityPoint]

# Achievements Schemas
class AchievementFullSchema(BaseModel):
    id: int
    title: str
    description: str
    icon: str
    gem_reward: int
    unlocked: bool
    progress_str: str
    progress_pct: float

# Dashboard & Daily Quests Summary
class QuestProgress(BaseModel):
    id: int
    title: str
    description: str
    progress: int
    target_count: int
    gem_reward: int
    xp_reward: int
    completed: bool
    claimed: bool

class ClaimQuestResponse(BaseModel):
    quest_id: int
    xp_earned: int
    gems_earned: int
    new_xp: int
    new_gems: int

class AchievementItem(BaseModel):
    id: int
    title: str
    description: str
    icon: str
    gem_reward: int
    unlocked: bool

class DashboardSummaryResponse(BaseModel):
    user: UserResponse
    league_name: str
    current_lesson_id: int
    current_lesson_title: str
    daily_quests: List[QuestProgress]
    recent_achievements: List[AchievementItem]
    words_learned: int
    total_words: int
    course_progress_pct: float
    srs_due_count: int
    srs_next_words: List[str]
    has_active_session: bool = False
    active_session_info: Optional[ActiveSessionResponse] = None

# Words & Stages
class WordSchema(BaseModel):
    id: int
    word_en: str
    translation_ru: str
    phonetic: Optional[str] = None
    level: str
    example_sentence: Optional[str] = None

    class Config:
        from_attributes = True

class StageSchema(BaseModel):
    stage_number: int
    words: List[WordSchema]

class LessonWorkoutResponse(BaseModel):
    lesson_id: int
    lesson_num: int
    lesson_title: str
    level: str
    stages: List[StageSchema]
    all_words: List[WordSchema]

# Final Test Schemas
class FinalTestAnswer(BaseModel):
    word_id: int
    user_answer: str
    is_correct: bool

class FinalTestSubmitRequest(BaseModel):
    lesson_num: int
    level: str
    answers: List[FinalTestAnswer]

class FinalTestSubmitResponse(BaseModel):
    total_questions: int
    correct_count: int
    score_percent: float
    medal: str
    completed: bool
    xp_earned: int
    gems_earned: int
    incorrect_words: List[WordSchema]
    streak_count: int
    lives_remaining: int
    new_gems_balance: int
    new_achievements: List[str] = []

# Cosmetics & Activity
class EquipCosmeticRequest(BaseModel):
    item_type: str
    item_id: str

class BuyCosmeticRequest(BaseModel):
    item_type: str
    item_id: str
    cost: int

class ShopFreezeResponse(BaseModel):
    success: bool
    message: str
    gems_balance: int
    streak_freeze_active: bool

class ActivityDay(BaseModel):
    date: str
    count: int
    level: int

class LeagueCompetitor(BaseModel):
    rank: int
    username: str
    avatar_id: str
    border_id: str
    weekly_xp: int
    is_bot: bool
    is_user: bool

class LeagueLeaderboardResponse(BaseModel):
    league_name: str
    league_level: int
    season_time_remaining: str
    competitors: List[LeagueCompetitor]

class DifficultWord(BaseModel):
    id: int
    word_en: str
    translation_ru: str
    phonetic: Optional[str] = None
    level: str
    error_count: int
    consecutive_correct: int
    interval_stage: int
    next_review_interval: int
    next_review_date: Optional[str] = None
    is_difficult: bool

class SpacedReviewSubmitRequest(BaseModel):
    word_id: int
    is_correct: bool

class SpacedReviewSubmitResponse(BaseModel):
    word_id: int
    is_correct: bool
    consecutive_correct: int
    interval_stage: int
    next_review_interval: int
    next_review_date: str
    is_learned: bool

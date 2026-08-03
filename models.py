from sqlalchemy import Column, Integer, String, Boolean, ForeignKey, DateTime, Text, Float
from sqlalchemy.orm import relationship
from datetime import datetime
from database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    
    streak_count = Column(Integer, default=0)
    last_active_date = Column(String, nullable=True) # YYYY-MM-DD
    gems_balance = Column(Integer, default=100)
    streak_freeze_active = Column(Boolean, default=False)
    
    xp = Column(Integer, default=0)
    level = Column(Integer, default=1)
    lives = Column(Integer, default=5)
    current_league = Column(Integer, default=1)
    favorite_course = Column(String, default="B1")
    is_admin = Column(Boolean, default=False)
    placement_completed = Column(Boolean, default=False)
    unlocked_lessons = Column(Text, default="B1:1,B2:1,C1:1")
    
    avatar_id = Column(String, default="cat")
    border_id = Column(String, default="default")
    badge_id = Column(String, default="none")
    pet_id = Column(String, default="none")
    unlocked_items = Column(Text, default="cat,default,none")

    progress_records = relationship("UserProgress", back_populates="user", cascade="all, delete-orphan")
    achievements = relationship("UserAchievement", back_populates="user", cascade="all, delete-orphan")
    adaptive_reviews = relationship("AdaptiveReview", back_populates="user", cascade="all, delete-orphan")
    activities = relationship("UserActivity", back_populates="user", cascade="all, delete-orphan")
    lesson_progress = relationship("UserLesson", back_populates="user", cascade="all, delete-orphan")
    user_quests = relationship("UserQuest", back_populates="user", cascade="all, delete-orphan")
    favorite_words = relationship("UserFavoriteWord", back_populates="user", cascade="all, delete-orphan")
    active_session = relationship("ActiveWorkoutSession", back_populates="user", uselist=False, cascade="all, delete-orphan")


class ActiveWorkoutSession(Base):
    __tablename__ = "active_workout_sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, index=True, nullable=False)
    level_code = Column(String, nullable=False)
    lesson_num = Column(Integer, nullable=False)
    stage_index = Column(Integer, default=0)
    step_index = Column(Integer, default=1)
    sub_index = Column(Integer, default=0)
    correct_count = Column(Integer, default=0)
    incorrect_count = Column(Integer, default=0)
    lives_remaining = Column(Integer, default=5)
    xp_gained = Column(Integer, default=0)
    gems_gained = Column(Integer, default=0)
    progress_percent = Column(Float, default=0.0)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="active_session")


class Word(Base):
    __tablename__ = "words"

    id = Column(Integer, primary_key=True, index=True)
    word_en = Column(String, index=True, nullable=False)
    translation_ru = Column(String, nullable=False)
    phonetic = Column(String, nullable=True)
    level = Column(String, index=True, nullable=False)
    example_sentence = Column(Text, nullable=True)

    progress_records = relationship("UserProgress", back_populates="word", cascade="all, delete-orphan")
    adaptive_reviews = relationship("AdaptiveReview", back_populates="word", cascade="all, delete-orphan")
    favorites = relationship("UserFavoriteWord", back_populates="word", cascade="all, delete-orphan")


class UserFavoriteWord(Base):
    __tablename__ = "user_favorite_words"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    word_id = Column(Integer, ForeignKey("words.id"), index=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="favorite_words")
    word = relationship("Word", back_populates="favorites")


class Friendship(Base):
    __tablename__ = "friendships"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    friend_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    status = Column(String, default="accepted")
    created_at = Column(DateTime, default=datetime.utcnow)


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, index=True)
    sender_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    receiver_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    message_text = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class Chapter(Base):
    __tablename__ = "chapters"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    level = Column(String, index=True, nullable=False)
    order = Column(Integer, default=1)

    lessons = relationship("Lesson", back_populates="chapter", cascade="all, delete-orphan")


class Lesson(Base):
    __tablename__ = "lessons"

    id = Column(Integer, primary_key=True, index=True)
    chapter_id = Column(Integer, ForeignKey("chapters.id"), index=True, nullable=False)
    title = Column(String, nullable=False)
    order = Column(Integer, default=1)
    xp_reward = Column(Integer, default=15)
    gem_reward = Column(Integer, default=10)

    chapter = relationship("Chapter", back_populates="lessons")


class UserLesson(Base):
    __tablename__ = "user_lessons"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    lesson_id = Column(Integer, default=1)
    level_code = Column(String, index=True, default="B1")
    lesson_num = Column(Integer, default=1)
    completed = Column(Boolean, default=False)
    score = Column(Integer, default=0)

    user = relationship("User", back_populates="lesson_progress")


class AdaptiveReview(Base):
    __tablename__ = "adaptive_reviews"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    word_id = Column(Integer, ForeignKey("words.id"), index=True, nullable=False)
    
    error_count = Column(Integer, default=0)
    consecutive_correct = Column(Integer, default=0)
    interval_stage = Column(Integer, default=1)
    next_review_interval = Column(Integer, default=1)
    next_review_date = Column(String, nullable=True)
    last_error = Column(DateTime, default=datetime.utcnow)
    mastered = Column(Boolean, default=False)
    is_difficult = Column(Boolean, default=True)

    user = relationship("User", back_populates="adaptive_reviews")
    word = relationship("Word", back_populates="adaptive_reviews")


class UserActivity(Base):
    __tablename__ = "user_activities"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    activity_date = Column(String, index=True, nullable=False)
    xp_earned = Column(Integer, default=0)
    words_practiced = Column(Integer, default=0)

    user = relationship("User", back_populates="activities")


class DailyQuest(Base):
    __tablename__ = "daily_quests"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    description = Column(String, nullable=False)
    target_count = Column(Integer, default=1)
    gem_reward = Column(Integer, default=20)
    xp_reward = Column(Integer, default=30)

    user_quests = relationship("UserQuest", back_populates="quest")


class UserQuest(Base):
    __tablename__ = "user_quests"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    quest_id = Column(Integer, ForeignKey("daily_quests.id"), index=True, nullable=False)
    progress = Column(Integer, default=0)
    completed = Column(Boolean, default=False)
    claimed = Column(Boolean, default=False)

    user = relationship("User", back_populates="user_quests")
    quest = relationship("DailyQuest", back_populates="user_quests")


class LeagueBot(Base):
    __tablename__ = "league_bots"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, nullable=False)
    avatar_id = Column(String, default="cat")
    border_id = Column(String, default="default")
    league = Column(Integer, index=True, default=1)
    weekly_xp = Column(Integer, default=0)


class UserProgress(Base):
    __tablename__ = "user_progress"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    word_id = Column(Integer, ForeignKey("words.id"), index=True, nullable=False)
    status = Column(String, default="learning")
    next_review_date = Column(String, nullable=True)

    user = relationship("User", back_populates="progress_records")
    word = relationship("Word", back_populates="progress_records")


class Achievement(Base):
    __tablename__ = "achievements"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    description = Column(String, nullable=False)
    icon = Column(String, nullable=False)
    gem_reward = Column(Integer, default=20)

    user_achievements = relationship("UserAchievement", back_populates="achievement")


class UserAchievement(Base):
    __tablename__ = "user_achievements"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    achievement_id = Column(Integer, ForeignKey("achievements.id"), index=True, nullable=False)
    unlocked_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="achievements")
    achievement = relationship("Achievement", back_populates="user_achievements")

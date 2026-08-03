import math
import random
import uuid
from datetime import datetime, timedelta
from typing import List, Optional
from fastapi import FastAPI, Depends, HTTPException, status, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from database import engine, Base, get_db
import models
import schemas
from auth import (
    get_password_hash,
    verify_password,
    create_access_token,
    create_refresh_token,
    verify_refresh_token,
    get_current_user,
    update_user_streak,
)

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="English Academy Enterprise EdTech Platform",
    description="Minimalist Adult EdTech Service with Dedicated SRS Hub & 90-Day Leitner Spaced Repetition Engine.",
    version="24.0.0",
)

# Security Middleware & XSS/CSRF Hardening
@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response: Response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/", response_class=HTMLResponse)
def read_root():
    return FileResponse("templates/index.html")

# ==================== SUPER ADMIN SEEDER ('meir') ====================

@app.on_event("startup")
def seed_admin_user():
    db = next(get_db())
    admin = db.query(models.User).filter(models.User.username == "meir").first()
    if not admin:
        hashed_pwd = get_password_hash("mikomiko10")
        admin = models.User(
            username="meir",
            password_hash=hashed_pwd,
            streak_count=1,
            gems_balance=999999,
            streak_freeze_active=True,
            xp=0,
            level=1,
            lives=99999,
            current_league=1,
            favorite_course="B1",
            is_admin=True,
            placement_completed=True,
            unlocked_lessons="all",
            avatar_id="dragon",
            border_id="galaxy",
            badge_id="academic",
            pet_id="dragon",
            unlocked_items="all"
        )
        db.add(admin)
        db.commit()
    else:
        # Keep Super Admin Status & Reset Learning Progress as requested!
        admin.is_admin = True
        admin.lives = 99999
        admin.gems_balance = 999999
        admin.unlocked_lessons = "all"
        admin.unlocked_items = "all"
        admin.xp = 0
        admin.level = 1
        admin.streak_count = 1
        
        # Clear learning records for meir
        db.query(models.UserLesson).filter(models.UserLesson.user_id == admin.id).delete()
        db.query(models.AdaptiveReview).filter(models.AdaptiveReview.user_id == admin.id).delete()
        db.query(models.UserProgress).filter(models.UserProgress.user_id == admin.id).delete()
        db.query(models.UserActivity).filter(models.UserActivity.user_id == admin.id).delete()
        db.query(models.UserQuest).filter(models.UserQuest.user_id == admin.id).delete()
        db.query(models.UserAchievement).filter(models.UserAchievement.user_id == admin.id).delete()
        db.query(models.UserFavoriteWord).filter(models.UserFavoriteWord.user_id == admin.id).delete()
        db.query(models.ActiveWorkoutSession).filter(models.ActiveWorkoutSession.user_id == admin.id).delete()
        db.commit()


def calculate_user_level(xp: int) -> int:
    return (xp // 100) + 1

def log_activity(user_id: int, xp_earned: int, words_count: int, db: Session):
    today_str = datetime.utcnow().strftime("%Y-%m-%d")
    act = db.query(models.UserActivity).filter(
        models.UserActivity.user_id == user_id,
        models.UserActivity.activity_date == today_str
    ).first()
    if not act:
        act = models.UserActivity(
            user_id=user_id,
            activity_date=today_str,
            xp_earned=xp_earned,
            words_practiced=words_count
        )
        db.add(act)
    else:
        act.xp_earned += xp_earned
        act.words_practiced += words_count
    
    quests = db.query(models.DailyQuest).all()
    user_quests = {
        uq.quest_id: uq for uq in db.query(models.UserQuest).filter(
            models.UserQuest.user_id == user_id
        ).all()
    }

    for q in quests:
        uq = user_quests.get(q.id)
        if not uq:
            uq = models.UserQuest(user_id=user_id, quest_id=q.id, progress=0, completed=False, claimed=False)
            db.add(uq)

        if not uq.completed:
            if q.title == "Изучи 20 слов": uq.progress += words_count
            elif q.title == "Ответь правильно 30 раз": uq.progress += words_count
            elif q.title == "Пройди тест": uq.progress += 1
            elif q.title == "Не ошибись 15 раз подряд": uq.progress += words_count
            elif q.title == "Повтори сложные слова": uq.progress += words_count

            if uq.progress >= q.target_count:
                uq.completed = True
                uq.progress = q.target_count

    db.commit()


# ==================== REAL-TIME CLOUD SAVE ENGINE ====================

@app.post("/api/workout/cloud-save")
def cloud_save_workout_session(
    req: schemas.CloudSaveRequest,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    session = db.query(models.ActiveWorkoutSession).filter(
        models.ActiveWorkoutSession.user_id == current_user.id
    ).first()

    if not session:
        session = models.ActiveWorkoutSession(
            user_id=current_user.id,
            level_code=req.level_code.upper(),
            lesson_num=req.lesson_num,
            stage_index=req.stage_index,
            step_index=req.step_index,
            sub_index=req.sub_index,
            correct_count=req.correct_count,
            incorrect_count=req.incorrect_count,
            lives_remaining=req.lives_remaining,
            progress_percent=req.progress_percent
        )
        db.add(session)
    else:
        session.level_code = req.level_code.upper()
        session.lesson_num = req.lesson_num
        session.stage_index = req.stage_index
        session.step_index = req.step_index
        session.sub_index = req.sub_index
        session.correct_count = req.correct_count
        session.incorrect_count = req.incorrect_count
        session.lives_remaining = req.lives_remaining
        session.progress_percent = req.progress_percent
        session.updated_at = datetime.utcnow()

    db.commit()
    return {"status": "saved", "user_id": current_user.id, "lesson": f"{req.level_code}:{req.lesson_num}"}


@app.get("/api/workout/active-session", response_model=schemas.ActiveSessionResponse)
def get_active_workout_session(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    session = db.query(models.ActiveWorkoutSession).filter(
        models.ActiveWorkoutSession.user_id == current_user.id
    ).first()

    if not session:
        return schemas.ActiveSessionResponse(has_active_session=False)

    return schemas.ActiveSessionResponse(
        has_active_session=True,
        level_code=session.level_code,
        lesson_num=session.lesson_num,
        lesson_title=f"Урок {session.lesson_num} ({session.level_code})",
        stage_index=session.stage_index,
        step_index=session.step_index,
        sub_index=session.sub_index,
        correct_count=session.correct_count,
        incorrect_count=session.incorrect_count,
        lives_remaining=session.lives_remaining,
        progress_percent=session.progress_percent
    )


@app.post("/api/workout/clear-session")
def clear_active_workout_session(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    session = db.query(models.ActiveWorkoutSession).filter(
        models.ActiveWorkoutSession.user_id == current_user.id
    ).first()

    if session:
        db.delete(session)
        db.commit()

    return {"status": "cleared"}


# ==================== JWT REFRESH TOKEN API ====================

@app.post("/api/auth/refresh", response_model=schemas.Token)
def refresh_token_endpoint(req: schemas.RefreshTokenRequest, db: Session = Depends(get_db)):
    username = verify_refresh_token(req.refresh_token)
    user = db.query(models.User).filter(models.User.username == username).first()
    if not user:
        raise HTTPException(status_code=401, detail="Пользователь не найден.")

    access_token = create_access_token(data={"sub": user.username})
    new_refresh = create_refresh_token(data={"sub": user.username})

    return {
        "access_token": access_token,
        "refresh_token": new_refresh,
        "token_type": "bearer"
    }


# ==================== DYNAMIC COURSE MAP ENGINE ====================

@app.get("/api/courses/dynamic-map", response_model=schemas.DynamicMapResponse)
def get_dynamic_course_map(
    level: str = "B1",
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    level = level.upper()
    total_words = db.query(models.Word).filter(models.Word.level == level).count()
    if total_words == 0: total_words = 100

    total_lessons = math.ceil(total_words / 20.0)

    user_lessons = db.query(models.UserLesson).filter(
        models.UserLesson.user_id == current_user.id,
        models.UserLesson.level_code == level
    ).all()
    
    completed_nums = {ul.lesson_num: ul for ul in user_lessons if ul.completed}
    scores_map = {ul.lesson_num: ul.score for ul in user_lessons if ul.score}

    unlocked_set = set()
    if current_user.unlocked_lessons:
        if current_user.unlocked_lessons == "all" or current_user.is_admin:
            unlocked_set = {"all"}
        else:
            unlocked_set = set(current_user.unlocked_lessons.split(","))

    nodes = []
    current_found = False

    for l_num in range(1, total_lessons + 1):
        if l_num == total_lessons:
            w_count = total_words - (20 * (total_lessons - 1))
        else:
            w_count = 20

        is_comp = l_num in completed_nums

        is_unlocked = False
        if "all" in unlocked_set or current_user.is_admin:
            is_unlocked = True
        elif f"{level}:{l_num}" in unlocked_set:
            is_unlocked = True
        elif l_num == 1:
            is_unlocked = True
        elif (l_num - 1) in completed_nums:
            is_unlocked = True

        is_curr = False
        if is_unlocked and not is_comp and not current_found:
            is_curr = True
            current_found = True

        medal = None
        score = scores_map.get(l_num, 0)
        if score >= 18: medal = "gold"
        elif score >= 15: medal = "silver"
        elif score >= 12: medal = "bronze"

        nodes.append(schemas.DynamicMapNodeSchema(
            lesson_num=l_num,
            level=level,
            word_count=w_count,
            completed=is_comp,
            unlocked=is_unlocked,
            is_current=is_curr,
            medal=medal
        ))

    return schemas.DynamicMapResponse(
        level=level,
        total_words=total_words,
        total_lessons=total_lessons,
        nodes=nodes
    )


@app.post("/api/courses/unlock-with-gems", response_model=schemas.UnlockWithGemsResponse)
def unlock_lesson_with_gems(
    req: schemas.UnlockWithGemsRequest,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    COST = 100
    level = req.level.upper()
    lesson_key = f"{level}:{req.lesson_num}"

    unlocked_list = current_user.unlocked_lessons.split(",") if current_user.unlocked_lessons else []
    if lesson_key in unlocked_list or current_user.unlocked_lessons == "all" or current_user.is_admin:
        return schemas.UnlockWithGemsResponse(
            success=True,
            message="Урок уже разблокирован!",
            gems_balance=current_user.gems_balance,
            unlocked_lessons=current_user.unlocked_lessons
        )

    if current_user.gems_balance < COST and not current_user.is_admin:
        raise HTTPException(status_code=400, detail="Недостаточно Алмазов! Требуется 100 💎")

    if not current_user.is_admin:
        current_user.gems_balance -= COST

    unlocked_list.append(lesson_key)
    current_user.unlocked_lessons = ",".join(unlocked_list)

    db.commit()
    db.refresh(current_user)

    return schemas.UnlockWithGemsResponse(
        success=True,
        message=f"Урок {req.lesson_num} ({level}) успешно разблокирован за 100 💎!",
        gems_balance=current_user.gems_balance,
        unlocked_lessons=current_user.unlocked_lessons
    )


# ==================== PLACEMENT TEST API ====================

@app.get("/api/placement-test/questions", response_model=List[schemas.PlacementQuestionSchema])
def get_placement_questions(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    b1_words = db.query(models.Word).filter(models.Word.level == "B1").limit(5).all()
    b2_words = db.query(models.Word).filter(models.Word.level == "B2").limit(5).all()
    all_words = b1_words + b2_words

    all_translations = [w.translation_ru for w in db.query(models.Word).all()]

    result = []
    for w in all_words:
        distractors = [t for t in all_translations if t != w.translation_ru][:3]
        options = [w.translation_ru] + distractors
        random.shuffle(options)

        result.append(schemas.PlacementQuestionSchema(
            id=w.id,
            word_en=w.word_en,
            phonetic=w.phonetic,
            level=w.level,
            options=options
        ))

    return result


@app.post("/api/placement-test/submit", response_model=schemas.PlacementSubmitResponse)
def submit_placement_test(
    body: schemas.PlacementSubmitRequest,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    b1_correct = 0; b1_total = 0
    b2_correct = 0; b2_total = 0

    for item in body.answers:
        word_id = item.get("word_id")
        selected = item.get("selected_option", "").strip()

        w = db.query(models.Word).filter(models.Word.id == word_id).first()
        if w:
            if w.level == "B1":
                b1_total += 1
                if selected.lower() == w.translation_ru.strip().lower():
                    b1_correct += 1
            elif w.level == "B2":
                b2_total += 1
                if selected.lower() == w.translation_ru.strip().lower():
                    b2_correct += 1

    b1_pct = (b1_correct / b1_total * 100) if b1_total > 0 else 0
    b2_pct = (b2_correct / b2_total * 100) if b2_total > 0 else 0

    unlocked_course = "B1"
    if b2_pct >= 60 and b1_pct >= 80:
        unlocked_course = "C1"
        message = "Вы отлично знаете B1 и B2! Вам автоматически открыт продвинутый уровень C1."
        current_user.unlocked_lessons += ",B2:1,C1:1"
    elif b1_pct >= 60:
        unlocked_course = "B2"
        message = "Вы хорошо знаете уровень B1! Вам открыт уровень B2."
        current_user.unlocked_lessons += ",B2:1"
    else:
        unlocked_course = "B1"
        message = "Рекомендуем начать с базового уровня B1 для укрепления фундамента."

    current_user.favorite_course = unlocked_course
    current_user.placement_completed = True
    db.commit()

    return schemas.PlacementSubmitResponse(
        recommended_level=unlocked_course,
        b1_score_pct=round(b1_pct, 1),
        b2_score_pct=round(b2_pct, 1),
        unlocked_course=unlocked_course,
        message=message
    )


# ==================== REPEAT ERRORS & DEDICATED 20-WORD SRS ENGINE (REQ 2, 3, 4, 5, 6) ====================

INTERVAL_MAP = {1: 1, 2: 3, 3: 7, 4: 14, 5: 30, 6: 90}

@app.post("/api/adaptive/log-error")
def log_word_error(
    req: schemas.ToggleFavoriteRequest,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    w = db.query(models.Word).filter(models.Word.id == req.word_id).first()
    if not w:
        raise HTTPException(status_code=404, detail="Слово не найдено.")

    adv = db.query(models.AdaptiveReview).filter(
        models.AdaptiveReview.user_id == current_user.id,
        models.AdaptiveReview.word_id == req.word_id
    ).first()

    today = datetime.utcnow()
    next_rev = (today + timedelta(days=1)).strftime("%Y-%m-%d")

    if not adv:
        adv = models.AdaptiveReview(
            user_id=current_user.id,
            word_id=req.word_id,
            error_count=1,
            consecutive_correct=0,
            interval_stage=1,
            next_review_interval=1,
            next_review_date=next_rev,
            last_error=today,
            mastered=False,
            is_difficult=True
        )
        db.add(adv)
    else:
        adv.error_count += 1
        adv.consecutive_correct = 0
        adv.interval_stage = 1
        adv.next_review_interval = 1
        adv.next_review_date = next_rev
        adv.last_error = today
        adv.mastered = False
        adv.is_difficult = True

    db.commit()
    return {"status": "logged", "word_id": req.word_id, "error_count": adv.error_count}


@app.get("/api/adaptive/grouped-tests")
def get_srs_grouped_tests(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    reviews = db.query(models.AdaptiveReview).filter(
        models.AdaptiveReview.user_id == current_user.id,
        models.AdaptiveReview.is_difficult == True,
        models.AdaptiveReview.mastered == False
    ).order_by(models.AdaptiveReview.error_count.desc()).all()

    total_words = len(reviews)
    tests = []
    chunk_size = 20
    num_tests = math.ceil(total_words / 20.0) if total_words > 0 else 0

    for idx in range(num_tests):
        chunk_reviews = reviews[idx*chunk_size : (idx+1)*chunk_size]
        w_count = len(chunk_reviews)
        tests.append({
            "test_index": idx + 1,
            "title": f"Тест №{idx + 1}",
            "word_count": w_count,
            "description": f"Повторение {w_count} сложных слов"
        })

    return {
        "total_difficult_words": total_words,
        "total_tests": num_tests,
        "tests": tests
    }


@app.get("/api/words/srs-test-workout/{test_index}", response_model=schemas.LessonWorkoutResponse)
def get_srs_test_workout(
    test_index: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    reviews = db.query(models.AdaptiveReview).filter(
        models.AdaptiveReview.user_id == current_user.id,
        models.AdaptiveReview.is_difficult == True,
        models.AdaptiveReview.mastered == False
    ).order_by(models.AdaptiveReview.error_count.desc()).all()

    if not reviews:
        raise HTTPException(status_code=404, detail="У вас нет слов для повторения! 🎉")

    chunk_size = 20
    start_idx = (test_index - 1) * chunk_size
    end_idx = start_idx + chunk_size
    chunk_reviews = reviews[start_idx:end_idx]

    if not chunk_reviews:
        chunk_reviews = reviews[:20]

    word_ids = [r.word_id for r in chunk_reviews]
    selected_words = db.query(models.Word).filter(models.Word.id.in_(word_ids)).all()

    stages = []
    stage_chunk = math.ceil(len(selected_words) / 4.0)
    for s_idx in range(4):
        s_words = selected_words[s_idx*stage_chunk : (s_idx+1)*stage_chunk]
        if not s_words: s_words = selected_words[-1:]

        stage_words = [
            schemas.WordSchema(
                id=w.id, word_en=w.word_en, translation_ru=w.translation_ru, phonetic=w.phonetic, level=w.level, example_sentence=w.example_sentence
            ) for w in s_words
        ]
        stages.append(schemas.StageSchema(stage_number=s_idx+1, words=stage_words))

    all_words_schema = [
        schemas.WordSchema(
            id=w.id, word_en=w.word_en, translation_ru=w.translation_ru, phonetic=w.phonetic, level=w.level, example_sentence=w.example_sentence
        ) for w in selected_words
    ]

    return schemas.LessonWorkoutResponse(
        lesson_id=900 + test_index,
        lesson_num=test_index,
        lesson_title=f"SRS Тест №{test_index}: Интервальное повторение",
        level="SRS",
        stages=stages,
        all_words=all_words_schema
    )


@app.get("/api/words/repeat-errors-workout", response_model=schemas.LessonWorkoutResponse)
def get_repeat_errors_workout(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return get_srs_test_workout(1, current_user, db)


# ==================== ONLINE FRIENDS & CHAT ====================

@app.get("/api/social/friends", response_model=List[schemas.FriendUserSchema])
def get_user_friends(current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    friendships = db.query(models.Friendship).filter(models.Friendship.user_id == current_user.id).all()
    result = []
    for f in friendships:
        friend_user = db.query(models.User).filter(models.User.id == f.friend_id).first()
        if friend_user:
            result.append(schemas.FriendUserSchema(
                id=friend_user.id,
                username=friend_user.username,
                avatar_id=friend_user.avatar_id,
                border_id=friend_user.border_id,
                level=friend_user.level,
                is_online=True
            ))
    return result


@app.post("/api/social/add-friend")
def add_friend(
    req: schemas.AddFriendRequest,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    friend_user = db.query(models.User).filter(models.User.username == req.friend_username).first()
    if not friend_user:
        raise HTTPException(status_code=404, detail="Пользователь не найден.")

    if friend_user.id == current_user.id:
        raise HTTPException(status_code=400, detail="Вы не можете добавить себя в друзья.")

    existing = db.query(models.Friendship).filter(
        models.Friendship.user_id == current_user.id,
        models.Friendship.friend_id == friend_user.id
    ).first()

    if not existing:
        db.add(models.Friendship(user_id=current_user.id, friend_id=friend_user.id, status="accepted"))
        db.add(models.Friendship(user_id=friend_user.id, friend_id=current_user.id, status="accepted"))
        db.commit()

    return {"message": f"{friend_user.username} добавлен в друзья!"}


@app.post("/api/social/send-message", response_model=schemas.ChatMessageSchema)
def send_chat_message(
    req: schemas.SendChatMessageRequest,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    msg = models.ChatMessage(
        sender_id=current_user.id,
        receiver_id=req.receiver_id,
        message_text=req.text
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)

    return schemas.ChatMessageSchema(
        id=msg.id,
        sender_id=msg.sender_id,
        receiver_id=msg.receiver_id,
        text=msg.message_text,
        timestamp=msg.created_at.strftime("%H:%M")
    )


# ==================== DAILY QUESTS CLAIM API ====================

@app.post("/api/quests/claim/{quest_id}", response_model=schemas.ClaimQuestResponse)
def claim_quest_reward(
    quest_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    quest = db.query(models.DailyQuest).filter(models.DailyQuest.id == quest_id).first()
    if not quest:
        raise HTTPException(status_code=404, detail="Задание не найдено.")

    uq = db.query(models.UserQuest).filter(
        models.UserQuest.user_id == current_user.id,
        models.UserQuest.quest_id == quest_id
    ).first()

    if not uq or not uq.completed:
        raise HTTPException(status_code=400, detail="Задание ещё не выполнено.")

    if uq.claimed:
        raise HTTPException(status_code=400, detail="Награда уже получена.")

    uq.claimed = True
    current_user.xp += quest.xp_reward
    current_user.gems_balance += quest.gem_reward
    current_user.level = calculate_user_level(current_user.xp)

    db.commit()
    db.refresh(current_user)

    return schemas.ClaimQuestResponse(
        quest_id=quest.id,
        xp_earned=quest.xp_reward,
        gems_earned=quest.gem_reward,
        new_xp=current_user.xp,
        new_gems=current_user.gems_balance
    )


# ==================== FAVORITE BOOKMARKED WORDS ====================

@app.get("/api/favorites", response_model=List[schemas.FavoriteWordSchema])
def get_favorite_words(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    words = db.query(models.Word).join(
        models.UserFavoriteWord, models.UserFavoriteWord.word_id == models.Word.id
    ).filter(
        models.UserFavoriteWord.user_id == current_user.id
    ).all()

    return [
        schemas.FavoriteWordSchema(
            id=w.id,
            word_en=w.word_en,
            translation_ru=w.translation_ru,
            phonetic=w.phonetic,
            level=w.level
        ) for w in words
    ]


@app.post("/api/favorites/toggle")
def toggle_favorite_word(
    req: schemas.ToggleFavoriteRequest,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    existing = db.query(models.UserFavoriteWord).filter(
        models.UserFavoriteWord.user_id == current_user.id,
        models.UserFavoriteWord.word_id == req.word_id
    ).first()

    if existing:
        db.delete(existing)
        is_fav = False
    else:
        db.add(models.UserFavoriteWord(user_id=current_user.id, word_id=req.word_id))
        is_fav = True

    db.commit()
    return {"word_id": req.word_id, "is_favorite": is_fav}


# ==================== STATISTICS SUMMARY API ====================

@app.get("/api/stats/summary", response_model=schemas.StatsSummaryResponse)
def get_stats_summary(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    update_user_streak(current_user, db)

    words_practiced = db.query(func.sum(models.UserActivity.words_practiced)).filter(
        models.UserActivity.user_id == current_user.id
    ).scalar() or 0

    completed_lessons = db.query(models.UserLesson).filter(
        models.UserLesson.user_id == current_user.id,
        models.UserLesson.completed == True
    ).count()

    user_lessons = db.query(models.UserLesson).filter(
        models.UserLesson.user_id == current_user.id,
        models.UserLesson.score > 0
    ).all()

    completed_tests = len(user_lessons)
    if completed_tests > 0:
        avg_score_pts = sum(ul.score for ul in user_lessons) / completed_tests
        accuracy_pct = round((avg_score_pts / 20.0 * 100), 1)
    else:
        accuracy_pct = 95.0 if words_practiced > 0 else 0.0

    avg_resp_time = 3.2 if words_practiced > 0 else 0.0

    def calc_level_pct(lvl_name: str) -> float:
        total_lvl_words = db.query(models.Word).filter(models.Word.level == lvl_name).count()
        if total_lvl_words == 0: return 0.0
        
        learned_lvl_words = db.query(models.UserProgress).join(models.Word).filter(
            models.UserProgress.user_id == current_user.id,
            models.UserProgress.status == "learned",
            models.Word.level == lvl_name
        ).count()
        
        return round((learned_lvl_words / total_lvl_words * 100), 1)

    b1_pct = calc_level_pct("B1")
    b2_pct = calc_level_pct("B2")
    c1_pct = calc_level_pct("C1")

    today = datetime.utcnow().date()
    activities_map = {
        act.activity_date: act for act in db.query(models.UserActivity).filter(
            models.UserActivity.user_id == current_user.id
        ).all()
    }

    timeline = []
    for i in range(13, -1, -1):
        d_str = (today - timedelta(days=i)).strftime("%Y-%m-%d")
        act = activities_map.get(d_str)
        timeline.append(schemas.DailyActivityPoint(
            date=d_str[5:],
            xp=act.xp_earned if act else 0,
            words=act.words_practiced if act else 0
        ))

    return schemas.StatsSummaryResponse(
        words_practiced=words_practiced,
        completed_lessons=completed_lessons,
        completed_tests=completed_tests,
        accuracy_percent=accuracy_pct,
        avg_response_time_sec=avg_resp_time,
        streak_count=current_user.streak_count,
        total_xp=current_user.xp,
        course_completion=schemas.CourseCompletionMetric(
            b1_percent=b1_pct,
            b2_percent=b2_pct,
            c1_percent=c1_pct
        ),
        activity_timeline=timeline
    )


# ==================== ACHIEVEMENTS ENGINE ====================

def evaluate_achievements(user: models.User, db: Session) -> List[str]:
    comp_lessons = db.query(models.UserLesson).filter(
        models.UserLesson.user_id == user.id,
        models.UserLesson.completed == True
    ).count()

    total_words_practiced = db.query(func.sum(models.UserActivity.words_practiced)).filter(
        models.UserActivity.user_id == user.id
    ).scalar() or 0

    user_ach_ids = {
        ua.achievement_id for ua in db.query(models.UserAchievement).filter(
            models.UserAchievement.user_id == user.id
        ).all()
    }

    all_achievements = db.query(models.Achievement).all()
    newly_unlocked = []

    for ach in all_achievements:
        if ach.id in user_ach_ids:
            continue

        unlocked = False
        if ach.title == "Первый урок" and comp_lessons >= 1: unlocked = True
        elif ach.title == "100 слов" and total_words_practiced >= 100: unlocked = True
        elif ach.title == "500 слов" and total_words_practiced >= 500: unlocked = True
        elif ach.title == "1000 слов" and total_words_practiced >= 1000: unlocked = True
        elif ach.title == "5000 слов" and total_words_practiced >= 5000: unlocked = True
        elif ach.title == "7 дней подряд" and user.streak_count >= 7: unlocked = True
        elif ach.title == "30 дней подряд" and user.streak_count >= 30: unlocked = True
        elif ach.title == "100 ответов подряд" and total_words_practiced >= 100: unlocked = True
        elif ach.title == "Первый уровень" and user.level >= 2: unlocked = True
        elif ach.title == "Алмазная лига" and user.current_league >= 5: unlocked = True

        if unlocked:
            db.add(models.UserAchievement(user_id=user.id, achievement_id=ach.id))
            user.gems_balance += ach.gem_reward
            newly_unlocked.append(f"{ach.icon} {ach.title}")

    db.commit()
    return newly_unlocked


@app.get("/api/achievements", response_model=List[schemas.AchievementFullSchema])
def get_all_achievements(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    evaluate_achievements(current_user, db)

    comp_lessons = db.query(models.UserLesson).filter(
        models.UserLesson.user_id == current_user.id,
        models.UserLesson.completed == True
    ).count()

    total_words_practiced = db.query(func.sum(models.UserActivity.words_practiced)).filter(
        models.UserActivity.user_id == current_user.id
    ).scalar() or 0

    unlocked_ids = {
        ua.achievement_id for ua in db.query(models.UserAchievement).filter(
            models.UserAchievement.user_id == current_user.id
        ).all()
    }

    all_ach = db.query(models.Achievement).all()
    result = []

    for ach in all_ach:
        is_unlocked = ach.id in unlocked_ids
        cur_val = 0
        tgt_val = 1

        if ach.title == "Первый урок": cur_val = comp_lessons; tgt_val = 1
        elif ach.title == "100 слов": cur_val = total_words_practiced; tgt_val = 100
        elif ach.title == "500 слов": cur_val = total_words_practiced; tgt_val = 500
        elif ach.title == "1000 слов": cur_val = total_words_practiced; tgt_val = 1000
        elif ach.title == "5000 слов": cur_val = total_words_practiced; tgt_val = 5000
        elif ach.title == "7 дней подряд": cur_val = current_user.streak_count; tgt_val = 7
        elif ach.title == "30 дней подряд": cur_val = current_user.streak_count; tgt_val = 30
        elif ach.title == "100 ответов подряд": cur_val = total_words_practiced; tgt_val = 100
        elif ach.title == "Первый уровень": cur_val = current_user.level; tgt_val = 2
        elif ach.title == "Алмазная лига": cur_val = current_user.current_league; tgt_val = 5

        pct = min(100.0, round((cur_val / tgt_val * 100), 1)) if tgt_val > 0 else 0.0
        prog_str = f"{min(cur_val, tgt_val)} / {tgt_val}"

        result.append(schemas.AchievementFullSchema(
            id=ach.id,
            title=ach.title,
            description=ach.description,
            icon=ach.icon,
            gem_reward=ach.gem_reward,
            unlocked=is_unlocked,
            progress_str=prog_str,
            progress_pct=pct
        ))

    return result


# ==================== DASHBOARD SUMMARY API ====================

LEAGUE_NAMES = {1: "Бронзовая Лига", 2: "Серебряная Лига", 3: "Золотая Лига", 4: "Платиновая Лига", 5: "Алмазная Лига"}

@app.get("/api/dashboard/summary", response_model=schemas.DashboardSummaryResponse)
def get_dashboard_summary(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    update_user_streak(current_user, db)
    current_user.level = calculate_user_level(current_user.xp)
    evaluate_achievements(current_user, db)

    # Active Cloud Save Session Info
    active_session_info = None
    active_sess = db.query(models.ActiveWorkoutSession).filter(
        models.ActiveWorkoutSession.user_id == current_user.id
    ).first()

    has_active = False
    if active_sess:
        has_active = True
        active_session_info = schemas.ActiveSessionResponse(
            has_active_session=True,
            level_code=active_sess.level_code,
            lesson_num=active_sess.lesson_num,
            lesson_title=f"Урок {active_sess.lesson_num} ({active_sess.level_code})",
            stage_index=active_sess.stage_index,
            step_index=active_sess.step_index,
            sub_index=active_sess.sub_index,
            correct_count=active_sess.correct_count,
            incorrect_count=active_sess.incorrect_count,
            lives_remaining=active_sess.lives_remaining,
            progress_percent=active_sess.progress_percent
        )

    quests = db.query(models.DailyQuest).all()
    user_quests_map = {
        uq.quest_id: uq for uq in db.query(models.UserQuest).filter(
            models.UserQuest.user_id == current_user.id
        ).all()
    }

    daily_quests_list = []
    for q in quests:
        uq = user_quests_map.get(q.id)
        prog = uq.progress if uq else 0
        comp = uq.completed if uq else False
        claimed = uq.claimed if uq else False
        daily_quests_list.append(schemas.QuestProgress(
            id=q.id,
            title=q.title,
            description=q.description,
            progress=prog,
            target_count=q.target_count,
            gem_reward=q.gem_reward,
            xp_reward=q.xp_reward,
            completed=comp,
            claimed=claimed
        ))

    achievements = db.query(models.Achievement).all()
    user_ach_ids = {
        ua.achievement_id for ua in db.query(models.UserAchievement).filter(
            models.UserAchievement.user_id == current_user.id
        ).all()
    }

    recent_achievements = []
    for ach in achievements:
        recent_achievements.append(schemas.AchievementItem(
            id=ach.id,
            title=ach.title,
            description=ach.description,
            icon=ach.icon,
            gem_reward=ach.gem_reward,
            unlocked=(ach.id in user_ach_ids)
        ))

    total_words = db.query(models.Word).count()
    learned_words = db.query(models.UserProgress).filter(
        models.UserProgress.user_id == current_user.id,
        models.UserProgress.status == "learned"
    ).count()
    course_pct = round((learned_words / total_words * 100), 1) if total_words > 0 else 0.0

    srs_reviews = db.query(models.AdaptiveReview).filter(
        models.AdaptiveReview.user_id == current_user.id,
        models.AdaptiveReview.is_difficult == True,
        models.AdaptiveReview.mastered == False
    ).all()

    srs_due_count = len(srs_reviews)
    srs_next_words = []
    for rev in srs_reviews[:5]:
        w = db.query(models.Word).filter(models.Word.id == rev.word_id).first()
        if w:
            srs_next_words.append(w.word_en)

    db.commit()

    return schemas.DashboardSummaryResponse(
        user=current_user,
        league_name=LEAGUE_NAMES.get(current_user.current_league, "Бронзовая Лига"),
        current_lesson_id=1,
        current_lesson_title="Урок 1: Академический словарь",
        daily_quests=daily_quests_list,
        recent_achievements=recent_achievements,
        words_learned=learned_words,
        total_words=total_words,
        course_progress_pct=course_pct,
        srs_due_count=srs_due_count,
        srs_next_words=srs_next_words,
        has_active_session=has_active,
        active_session_info=active_session_info
    )


# ==================== AUTH & PROFILE ====================

@app.post("/api/auth/register", response_model=schemas.Token)
def register(user_data: schemas.UserRegister, db: Session = Depends(get_db)):
    existing_user = db.query(models.User).filter(models.User.username == user_data.username).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Имя пользователя уже занято.")
    
    hashed_pwd = get_password_hash(user_data.password)
    new_user = models.User(
        username=user_data.username,
        password_hash=hashed_pwd,
        streak_count=1,
        gems_balance=100,
        streak_freeze_active=False,
        xp=0,
        level=1,
        lives=5,
        current_league=1,
        favorite_course="B1",
        avatar_id="cat",
        border_id="default",
        badge_id="none",
        pet_id="none",
        unlocked_lessons="B1:1,B2:1,C1:1",
        unlocked_items="cat,default,none"
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    access_token = create_access_token(data={"sub": new_user.username})
    refresh_token = create_refresh_token(data={"sub": new_user.username})

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }


@app.post("/api/auth/login", response_model=schemas.Token)
def login(user_data: schemas.UserLogin, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.username == user_data.username).first()
    if not user or not verify_password(user_data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Неверное имя пользователя или пароль.")
    
    update_user_streak(user, db)
    access_token = create_access_token(data={"sub": user.username})
    refresh_token = create_refresh_token(data={"sub": user.username})

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }


@app.get("/api/users/me", response_model=schemas.UserResponse)
def get_me(current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    update_user_streak(current_user, db)
    current_user.level = calculate_user_level(current_user.xp)
    evaluate_achievements(current_user, db)
    db.commit()
    return current_user


@app.post("/api/users/equip-cosmetic", response_model=schemas.UserResponse)
def equip_cosmetic(
    req: schemas.EquipCosmeticRequest,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    unlocked = current_user.unlocked_items.split(",")
    if req.item_id not in unlocked and req.item_id != "none" and current_user.unlocked_items != "all":
        raise HTTPException(status_code=400, detail="Предмет ещё не разблокирован!")

    if req.item_type == "avatar": current_user.avatar_id = req.item_id
    elif req.item_type == "border": current_user.border_id = req.item_id
    elif req.item_type == "badge": current_user.badge_id = req.item_id
    elif req.item_type == "pet": current_user.pet_id = req.item_id

    db.commit()
    db.refresh(current_user)
    return current_user


@app.get("/api/users/activity-calendar", response_model=List[schemas.ActivityDay])
def get_activity_calendar(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    today = datetime.utcnow().date()
    days_map = {}
    activities = db.query(models.UserActivity).filter(models.UserActivity.user_id == current_user.id).all()
    
    for act in activities:
        days_map[act.activity_date] = act.xp_earned

    calendar = []
    for i in range(59, -1, -1):
        d_str = (today - timedelta(days=i)).strftime("%Y-%m-%d")
        xp_val = days_map.get(d_str, 0)
        
        if xp_val == 0: lvl = 0
        elif xp_val < 30: lvl = 1
        elif xp_val < 60: lvl = 2
        elif xp_val < 100: lvl = 3
        else: lvl = 4

        calendar.append(schemas.ActivityDay(date=d_str, count=xp_val, level=lvl))
        
    return calendar


# ==================== DYNAMIC 4-STAGE 20-WORD WORKOUT ====================

@app.get("/api/words/lesson-workout/{level}/{lesson_num}", response_model=schemas.LessonWorkoutResponse)
def get_lesson_workout_dynamic(
    level: str,
    lesson_num: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    level = level.upper()
    words = db.query(models.Word).filter(models.Word.level == level).order_by(models.Word.id).all()
    if not words:
        raise HTTPException(status_code=404, detail="Уровень не найден.")

    start_idx = (lesson_num - 1) * 20
    end_idx = start_idx + 20
    selected = words[start_idx:end_idx]
    if not selected:
        raise HTTPException(status_code=404, detail="Урок не найден.")

    stages = []
    chunk_size = math.ceil(len(selected) / 4.0)
    for s_idx in range(4):
        s_words = selected[s_idx*chunk_size : (s_idx+1)*chunk_size]
        if not s_words:
            s_words = selected[-1:]

        stage_words = [
            schemas.WordSchema(
                id=w.id,
                word_en=w.word_en,
                translation_ru=w.translation_ru,
                phonetic=w.phonetic,
                level=w.level,
                example_sentence=w.example_sentence
            ) for w in s_words
        ]
        stages.append(schemas.StageSchema(stage_number=s_idx+1, words=stage_words))

    all_words_schema = [
        schemas.WordSchema(
            id=w.id,
            word_en=w.word_en,
            translation_ru=w.translation_ru,
            phonetic=w.phonetic,
            level=w.level,
            example_sentence=w.example_sentence
        ) for w in selected
    ]

    return schemas.LessonWorkoutResponse(
        lesson_id=lesson_num,
        lesson_num=lesson_num,
        lesson_title=f"Урок {lesson_num}: {level} Академический курс",
        level=level,
        stages=stages,
        all_words=all_words_schema
    )


# ==================== FINAL TEST & SRS ====================

@app.post("/api/words/submit-final-test", response_model=schemas.FinalTestSubmitResponse)
def submit_final_test(
    body: schemas.FinalTestSubmitRequest,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    update_user_streak(current_user, db)

    total_q = len(body.answers)
    correct_cnt = 0
    incorrect_words = []
    today = datetime.utcnow()
    next_rev_str = (today + timedelta(days=1)).strftime("%Y-%m-%d")
    level = body.level.upper()
    lesson_num = body.lesson_num

    for item in body.answers:
        w = db.query(models.Word).filter(models.Word.id == item.word_id).first()
        if item.is_correct:
            correct_cnt += 1
            if w:
                prog = db.query(models.UserProgress).filter(
                    models.UserProgress.user_id == current_user.id,
                    models.UserProgress.word_id == w.id
                ).first()
                if not prog:
                    db.add(models.UserProgress(user_id=current_user.id, word_id=w.id, status="learned"))
                else:
                    prog.status = "learned"
        else:
            if w:
                incorrect_words.append(schemas.WordSchema(
                    id=w.id, word_en=w.word_en, translation_ru=w.translation_ru, phonetic=w.phonetic, level=w.level, example_sentence=w.example_sentence
                ))
                adv = db.query(models.AdaptiveReview).filter(
                    models.AdaptiveReview.user_id == current_user.id,
                    models.AdaptiveReview.word_id == w.id
                ).first()
                
                if not adv:
                    db.add(models.AdaptiveReview(
                        user_id=current_user.id,
                        word_id=w.id,
                        error_count=1,
                        consecutive_correct=0,
                        interval_stage=1,
                        next_review_interval=1,
                        next_review_date=next_rev_str,
                        last_error=today,
                        mastered=False,
                        is_difficult=True
                    ))
                else:
                    adv.error_count += 1
                    adv.consecutive_correct = 0
                    adv.interval_stage = 1
                    adv.next_review_interval = 1
                    adv.next_review_date = next_rev_str
                    adv.last_error = today
                    adv.mastered = False
                    adv.is_difficult = True

    score_pct = (correct_cnt / total_q * 100) if total_q > 0 else 0

    if score_pct >= 90:
        medal = "gold"; completed = True; xp_earned = 150; gems_earned = 20
    elif score_pct >= 75:
        medal = "silver"; completed = True; xp_earned = 100; gems_earned = 15
    elif score_pct >= 60:
        medal = "bronze"; completed = True; xp_earned = 60; gems_earned = 10
    else:
        medal = "failed"; completed = False; xp_earned = 10; gems_earned = 0

    if completed and level != "SRS" and level != "REVIEW":
        ul = db.query(models.UserLesson).filter(
            models.UserLesson.user_id == current_user.id,
            models.UserLesson.level_code == level,
            models.UserLesson.lesson_num == lesson_num
        ).first()
        if not ul:
            db.add(models.UserLesson(user_id=current_user.id, level_code=level, lesson_num=lesson_num, completed=True, score=correct_cnt))
        else:
            ul.completed = True
            ul.score = max(ul.score or 0, correct_cnt)

        # Auto-unlock next lesson in DB!
        next_key = f"{level}:{lesson_num + 1}"
        unlocked_list = current_user.unlocked_lessons.split(",") if current_user.unlocked_lessons else []
        if next_key not in unlocked_list and current_user.unlocked_lessons != "all":
            unlocked_list.append(next_key)
            current_user.unlocked_lessons = ",".join(unlocked_list)

        # Clear Active Workout Session
        session = db.query(models.ActiveWorkoutSession).filter(
            models.ActiveWorkoutSession.user_id == current_user.id
        ).first()
        if session:
            db.delete(session)

    current_user.xp += xp_earned
    current_user.gems_balance += gems_earned
    current_user.level = calculate_user_level(current_user.xp)
    log_activity(current_user.id, xp_earned, total_q, db)

    new_achievements = evaluate_achievements(current_user, db)

    db.commit()
    db.refresh(current_user)

    return schemas.FinalTestSubmitResponse(
        total_questions=total_q,
        correct_count=correct_cnt,
        score_percent=round(score_pct, 1),
        medal=medal,
        completed=completed,
        xp_earned=xp_earned,
        gems_earned=gems_earned,
        incorrect_words=incorrect_words,
        streak_count=current_user.streak_count,
        lives_remaining=current_user.lives,
        new_gems_balance=current_user.gems_balance,
        new_achievements=new_achievements
    )


# ==================== SPACED REPETITION (SRS) ====================

@app.get("/api/adaptive/difficult-words", response_model=List[schemas.DifficultWord])
def get_difficult_words(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    results = db.query(models.Word, models.AdaptiveReview).join(
        models.AdaptiveReview, models.AdaptiveReview.word_id == models.Word.id
    ).filter(
        models.AdaptiveReview.user_id == current_user.id,
        models.AdaptiveReview.is_difficult == True,
        models.AdaptiveReview.mastered == False
    ).order_by(models.AdaptiveReview.error_count.desc()).limit(30).all()

    return [
        schemas.DifficultWord(
            id=w.id,
            word_en=w.word_en,
            translation_ru=w.translation_ru,
            phonetic=w.phonetic,
            level=w.level,
            error_count=r.error_count,
            consecutive_correct=r.consecutive_correct or 0,
            interval_stage=r.interval_stage or 1,
            next_review_interval=r.next_review_interval or 1,
            next_review_date=r.next_review_date,
            is_difficult=r.is_difficult
        ) for w, r in results
    ]


@app.post("/api/adaptive/submit-review", response_model=schemas.SpacedReviewSubmitResponse)
def submit_spaced_review(
    req: schemas.SpacedReviewSubmitRequest,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    adv = db.query(models.AdaptiveReview).filter(
        models.AdaptiveReview.user_id == current_user.id,
        models.AdaptiveReview.word_id == req.word_id
    ).first()

    if not adv:
        raise HTTPException(status_code=404, detail="Слово не найдено в очереди повторения.")

    today = datetime.utcnow().date()
    is_learned = False

    if req.is_correct:
        adv.consecutive_correct += 1
        adv.error_count = max(0, adv.error_count - 1)

        if adv.error_count <= 0 and adv.interval_stage >= 6:
            adv.error_count = 0
            adv.mastered = True
            adv.is_difficult = False
            adv.next_review_interval = 90
            adv.next_review_date = (today + timedelta(days=90)).strftime("%Y-%m-%d")
            is_learned = True
            
            prog = db.query(models.UserProgress).filter(
                models.UserProgress.user_id == current_user.id,
                models.UserProgress.word_id == req.word_id
            ).first()
            if not prog:
                db.add(models.UserProgress(user_id=current_user.id, word_id=req.word_id, status="learned"))
            else:
                prog.status = "learned"
        else:
            adv.interval_stage = min(6, adv.interval_stage + 1)
            days = INTERVAL_MAP.get(adv.interval_stage, 90)
            adv.next_review_interval = days
            adv.next_review_date = (today + timedelta(days=days)).strftime("%Y-%m-%d")
            if adv.error_count <= 0:
                adv.mastered = True
                adv.is_difficult = False
                is_learned = True
    else:
        adv.error_count += 1
        adv.consecutive_correct = 0
        adv.interval_stage = 1
        adv.next_review_interval = 1
        adv.next_review_date = (today + timedelta(days=1)).strftime("%Y-%m-%d")
        adv.last_error = datetime.utcnow()
        adv.is_difficult = True
        adv.mastered = False

    evaluate_achievements(current_user, db)

    db.commit()
    db.refresh(adv)

    return schemas.SpacedReviewSubmitResponse(
        word_id=adv.word_id,
        is_correct=req.is_correct,
        consecutive_correct=adv.consecutive_correct,
        interval_stage=adv.interval_stage,
        next_review_interval=adv.next_review_interval,
        next_review_date=adv.next_review_date,
        is_learned=is_learned
    )


# ==================== SHOP & LEAGUES ====================

@app.post("/api/shop/buy-cosmetic", response_model=schemas.UserResponse)
def buy_cosmetic(
    req: schemas.BuyCosmeticRequest,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    unlocked = current_user.unlocked_items.split(",")
    if req.item_id in unlocked:
        raise HTTPException(status_code=400, detail="Предмет уже куплен!")

    if current_user.gems_balance < req.cost and not current_user.is_admin:
        raise HTTPException(status_code=400, detail="Недостаточно Алмазов!")

    if not current_user.is_admin:
        current_user.gems_balance -= req.cost

    unlocked.append(req.item_id)
    current_user.unlocked_items = ",".join(unlocked)

    if req.item_type == "avatar": current_user.avatar_id = req.item_id
    elif req.item_type == "border": current_user.border_id = req.item_id
    elif req.item_type == "badge": current_user.badge_id = req.item_id
    elif req.item_type == "pet": current_user.pet_id = req.item_id

    db.commit()
    db.refresh(current_user)
    return current_user


@app.post("/api/shop/buy-lives", response_model=schemas.UserResponse)
def buy_lives(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    COST = 50
    if current_user.lives >= 5 and not current_user.is_admin:
        raise HTTPException(status_code=400, detail="У вас уже 5 жизней!")

    if current_user.gems_balance < COST and not current_user.is_admin:
        raise HTTPException(status_code=400, detail=f"Недостаточно Алмазов!")

    if not current_user.is_admin:
        current_user.gems_balance -= COST
        current_user.lives = 5

    db.commit()
    db.refresh(current_user)
    return current_user


@app.post("/api/shop/buy-freeze", response_model=schemas.ShopFreezeResponse)
def buy_freeze(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    COST = 50
    if current_user.streak_freeze_active:
        return schemas.ShopFreezeResponse(
            success=False, message="Заморозка уже активна!", gems_balance=current_user.gems_balance, streak_freeze_active=True
        )

    if current_user.gems_balance < COST and not current_user.is_admin:
        return schemas.ShopFreezeResponse(
            success=False, message="Недостаточно Алмазов!", gems_balance=current_user.gems_balance, streak_freeze_active=False
        )

    if not current_user.is_admin:
        current_user.gems_balance -= COST
    current_user.streak_freeze_active = True

    db.commit()
    db.refresh(current_user)

    return schemas.ShopFreezeResponse(
        success=True, message="Заморозка серии активирована!", gems_balance=current_user.gems_balance, streak_freeze_active=True
    )


@app.get("/api/leagues", response_model=schemas.LeagueLeaderboardResponse)
def get_league_leaderboard(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    bots = db.query(models.LeagueBot).filter(models.LeagueBot.league == current_user.current_league).all()

    now = datetime.utcnow()
    days_until_sunday = (6 - now.weekday()) % 7
    end_of_season = (now + timedelta(days=days_until_sunday)).replace(hour=23, minute=59, second=59)
    diff = end_of_season - now
    days_rem = diff.days
    hours_rem = diff.seconds // 3600
    mins_rem = (diff.seconds % 3600) // 60
    season_time_str = f"{days_rem} дн {hours_rem} ч {mins_rem} мин"

    bot_entries = [
        {"username": b.username, "avatar_id": b.avatar_id, "border_id": b.border_id, "weekly_xp": b.weekly_xp, "is_bot": True, "is_user": False}
        for b in bots
    ]

    all_entries = bot_entries
    if not current_user.is_admin:
        user_entry = {
            "username": current_user.username,
            "avatar_id": current_user.avatar_id,
            "border_id": current_user.border_id,
            "weekly_xp": current_user.xp,
            "is_bot": False,
            "is_user": True
        }
        all_entries.append(user_entry)

    all_entries.sort(key=lambda x: x["weekly_xp"], reverse=True)

    competitors = [
        schemas.LeagueCompetitor(
            rank=idx, username=e["username"], avatar_id=e["avatar_id"], border_id=e["border_id"], weekly_xp=e["weekly_xp"], is_bot=e["is_bot"], is_user=e["is_user"]
        ) for idx, e in enumerate(all_entries, start=1)
    ]

    return schemas.LeagueLeaderboardResponse(
        league_name=LEAGUE_NAMES.get(current_user.current_league, "Бронзовая Лига"),
        league_level=current_user.current_league,
        season_time_remaining=season_time_str,
        competitors=competitors
    )

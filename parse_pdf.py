import os
import re
import sys
import pypdf
from sqlalchemy.orm import Session
from database import engine, Base, SessionLocal
import models

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

Base.metadata.create_all(bind=engine)

def parse_pdf_file(filepath: str, level: str) -> list:
    print(f"Parsing PDF: '{os.path.basename(filepath)}' for Level {level}...")
    reader = pypdf.PdfReader(filepath)
    text = ""
    for page in reader.pages:
        t = page.extract_text()
        if t: text += t + "\n"

    lines = text.split("\n")
    words = []
    pattern = re.compile(r'^\s*\d*\s*([A-Za-z\s\-\'/]+?)\s+(\/[^/]+\/)?\s*(.+)$')

    for line in lines:
        line = line.strip()
        if not line: continue

        match = pattern.match(line)
        if match:
            w_en = match.group(1).strip()
            phonetic = match.group(2).strip() if match.group(2) else None
            t_ru = match.group(3).strip()

            if w_en and t_ru and re.match(r'^[A-Za-z\s\-\']+$', w_en) and len(w_en) > 1:
                words.append({
                    "word_en": w_en,
                    "translation_ru": t_ru,
                    "phonetic": phonetic,
                    "level": level,
                    "example_sentence": f"Example sentence with '{w_en}'."
                })

    print(f"Extracted {len(words)} words for level {level}.")
    return words

def populate_database():
    db: Session = SessionLocal()

    print("Re-creating database tables...")
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    base_dir = os.path.dirname(os.path.abspath(__file__))
    dir_files = os.listdir(base_dir)

    all_words = []
    
    b1_path = next((os.path.join(base_dir, f) for f in dir_files if 'B1' in f and f.endswith('.pdf')), None)
    b2_path = next((os.path.join(base_dir, f) for f in dir_files if 'B2' in f and f.endswith('.pdf')), None)
    c1_path = next((os.path.join(base_dir, f) for f in dir_files if 'C1' in f and f.endswith('.pdf')), None)

    if b1_path: all_words.extend(parse_pdf_file(b1_path, "B1"))
    if b2_path: all_words.extend(parse_pdf_file(b2_path, "B2"))
    if c1_path: all_words.extend(parse_pdf_file(c1_path, "C1"))

    inserted_count = 0
    for w in all_words:
        db_word = models.Word(
            word_en=w["word_en"],
            translation_ru=w["translation_ru"],
            phonetic=w["phonetic"],
            level=w["level"],
            example_sentence=w["example_sentence"]
        )
        db.add(db_word)
        inserted_count += 1

    db.commit()
    print(f"Total inserted words: {inserted_count}")

    # Seed Chapters & Lessons
    print("Seeding Chapters and Lessons...")
    chapters_data = [
        {"title": "Глава 1: Разговорные основы B1", "level": "B1", "order": 1, "lessons": ["Основы общения", "Бытовая лексика", "Работа и учеба", "Путешествия"]},
        {"title": "Глава 2: Продвинутое общение B1", "level": "B1", "order": 2, "lessons": ["Эмоции и чувства", "Культура и искусство", "Технологии", "Здоровье"]},
        {"title": "Глава 1: Бизнес и Карьера B2", "level": "B2", "order": 1, "lessons": ["Деловые переговоры", "Маркетинг и продажи", "Финансы", "Лидерство"]},
        {"title": "Глава 2: Академический дискурс B2", "level": "B2", "order": 2, "lessons": ["Наука и исследования", "Окружающая среда", "Политика", "Общество"]},
        {"title": "Глава 1: Мастерство и Идиомы C1", "level": "C1", "order": 1, "lessons": ["Сложные идиомы", "Продвинутая грамматика", "Публичные выступления", "Философия"]},
        {"title": "Глава 2: Профессиональный эксперт C1", "level": "C1", "order": 2, "lessons": ["Юридический английский", "Медицинские термины", "ИТ и ИИ термины", "Литература"]}
    ]

    for c_data in chapters_data:
        chap = models.Chapter(title=c_data["title"], level=c_data["level"], order=c_data["order"])
        db.add(chap)
        db.commit()
        db.refresh(chap)

        for idx, l_title in enumerate(c_data["lessons"], start=1):
            les = models.Lesson(chapter_id=chap.id, title=l_title, order=idx, xp_reward=30, gem_reward=15)
            db.add(les)

    print("Seeding Daily Quests...")
    quests = [
        models.DailyQuest(title="Пройти 1 урок", description="Завершите любой урок на медаль", target_count=1, gem_reward=20, xp_reward=30),
        models.DailyQuest(title="Ответить на 15 вопросов", description="Дайте 15 правильных ответов в упражнениях", target_count=15, gem_reward=25, xp_reward=40),
        models.DailyQuest(title="Набрать 100 XP", description="Заработайте 100 очков опыта за день", target_count=100, gem_reward=30, xp_reward=50)
    ]
    for q in quests: db.add(q)

    print("Seeding League Bots...")
    bot_names = ["Alex_Pro", "Elena_ENG", "John_Polyglot", "Sarah_Master", "Dmitry_B2", "Kate_C1", "Michael_XP", "Anna_Smart", "Victor_Top"]
    for idx, bname in enumerate(bot_names, start=1):
        bot = models.LeagueBot(username=bname, avatar_id="cat", border_id="default", league=1, weekly_xp=150 + idx * 45)
        db.add(bot)

    print("Seeding 10 Achievements...")
    achievements = [
        models.Achievement(title="Первый урок", description="Завершите ваш самый первый урок в академии", icon="🎓", gem_reward=30),
        models.Achievement(title="100 слов", description="Изучите или повторите 100 английских слов", icon="📖", gem_reward=50),
        models.Achievement(title="500 слов", description="Изучите или повторите 500 английских слов", icon="📚", gem_reward=100),
        models.Achievement(title="1000 слов", description="Изучите или повторите 1000 английских слов", icon="🧠", gem_reward=200),
        models.Achievement(title="5000 слов", description="Изучите или повторите 5000 английских слов", icon="🏆", gem_reward=500),
        models.Achievement(title="7 дней подряд", description="Занимайтесь каждый день 7 дней подряд", icon="🔥", gem_reward=70),
        models.Achievement(title="30 дней подряд", description="Занимайтесь каждый день 30 дней подряд", icon="⚡", gem_reward=300),
        models.Achievement(title="100 ответов подряд", description="Дайте 100 правильных ответов подряд без ошибок", icon="🎯", gem_reward=150),
        models.Achievement(title="Первый уровень", description="Достигните 2-го уровня аккаунта", icon="⭐", gem_reward=40),
        models.Achievement(title="Алмазная лига", description="Выйдите в высшую Алмазную лигу", icon="💎", gem_reward=400),
    ]
    for a in achievements: db.add(a)

    db.commit()
    db.close()
    print("Database populated successfully with all PDF words and 10 Achievements!")

if __name__ == "__main__":
    populate_database()

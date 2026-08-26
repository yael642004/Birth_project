import oracledb

import re
import sys
import os
import glob
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List, Dict, Any


# ======================================================================
# 1. STRUCTURED DATA MODEL  (maps directly onto your tables)
# ======================================================================

@dataclass
class ParsedCertificate:
    hospital_name_he: Optional[str] = None
    hospital_name_en: Optional[str] = None
    city: Optional[str] = None
    admission_number: Optional[str] = None
    issue_date: Optional[datetime] = None
    file_path: Optional[str] = None
    mother_full_name: Optional[str] = None
    mother_id_number: Optional[str] = None
    newborn_gender: Optional[str] = None
    newborn_id_number: Optional[str] = None
    birth_date: Optional[datetime] = None
    birth_time: Optional[str] = None
    staff_full_name: Optional[str] = None
    raw_text: str = ""

    def __str__(self):
        return (
            f"ParsedCertificate{{\n"
            f"  hospital={self.hospital_name_he} / {self.hospital_name_en} ({self.city})\n"
            f"  admission_number={self.admission_number}, issue_date={self.issue_date}\n"
            f"  mother={self.mother_full_name}, id={self.mother_id_number}\n"
            f"  newborn={self.newborn_gender}, id={self.newborn_id_number}, "
            f"  birth={self.birth_date} {self.birth_time}\n"
            f"  staff={self.staff_full_name}\n"
            f"}}"
        )


# ======================================================================
# 2. REGEX PATTERNS
# ======================================================================

HE = "\u05D0-\u05EA"

HOSPITAL_EN = re.compile(r"([A-Z][A-Z .]+MEDICAL CENTER)\s*,\s*([A-Za-z]+)")
PREFIXES = r"(?:[ה]?מרכז [ה]?רפואי|בית [ה]?חולים|ביה\"ח|אסותא)"
HOSPITAL_HE = re.compile(
    rf"({PREFIXES}[{HE}\"׳' \-–()]+?)"
    rf"(?:\s*,\s*([{HE}\- ]+?))?"
    rf"(?=\s*(?:מספר\s*אשפוז|,|\n|$))"
)
ADMISSION_NUM = re.compile(r"מספר\s*אשפוז\s*[:]?\s*(\d+)")
ISSUE_DATE = re.compile(r"תאריך\s*[:]?\s*(\d{2}/\d{2}/\d{4})")
MOTHER_LINE = re.compile(rf"הננו לאשר ש(?:הגב['׳]|מר)\s+([^\n\r]+)")
ID_NUMBER = re.compile(r"מס['׳]?\s*זהוי\s*(\d+)")
NEWBORN_LINE = re.compile(rf"יל(?:דה|ד)\s+(בן|בת)\s+מס['׳]?\s*זהוי\s*(\d+)")
BIRTH_DATETIME = re.compile(r"ביום\s*(\d{2}/\d{2}/\d{4})\s+(\d{2}:\d{2})")
HEBREW_NAME_PATTERN = re.compile(rf"[{HE}]+(?:[\-\s]+[{HE}]+)+")
DMY_FORMAT = "%d/%m/%Y"


# ======================================================================
# 3. STRUCTURED-FIELD PARSING
# ======================================================================

def parse_structured(lines: List[str]) -> ParsedCertificate:
    full_text = "\n".join(lines)
    c = ParsedCertificate(raw_text=full_text)

    m = HOSPITAL_HE.search(full_text)
    if m:
        c.hospital_name_he = m.group(1).strip()
        if m.group(2):
            c.city = m.group(2).strip()

    m = ADMISSION_NUM.search(full_text)
    if m:
        c.admission_number = m.group(1)

    m = ISSUE_DATE.search(full_text)
    if m:
        c.issue_date = datetime.strptime(m.group(1), DMY_FORMAT)

    m = MOTHER_LINE.search(full_text)
    if m:
        c.mother_full_name = m.group(1).strip()

    ids = ID_NUMBER.findall(full_text)
    if len(ids) >= 1:
        c.mother_id_number = ids[0]
    if len(ids) >= 2:
        c.newborn_id_number = ids[1]

    m = NEWBORN_LINE.search(full_text)
    if m:
        c.newborn_gender = m.group(1).strip()
        id_from_line = m.group(2).strip()
        if c.newborn_id_number and c.newborn_id_number != id_from_line:
            print(
                f"WARNING: newborn id mismatch ({c.newborn_id_number} vs "
                f"{id_from_line}) - check parsing",
                file=sys.stderr,
            )
        c.newborn_id_number = id_from_line

    birth_date_line_idx = None
    m = BIRTH_DATETIME.search(full_text)
    if m:
        c.birth_date = datetime.strptime(m.group(1), DMY_FORMAT)
        c.birth_time = m.group(2)
        for i, line in enumerate(lines):
            if BIRTH_DATETIME.search(line):
                birth_date_line_idx = i
                break

    if birth_date_line_idx is not None:
        for line in lines[birth_date_line_idx + 1:]:
            stripped = line.strip()
            if not stripped:
                continue

            hosp_match = HOSPITAL_HE.search(stripped)
            if hosp_match:
                candidate = stripped[:hosp_match.start()].strip()
                if candidate and HEBREW_NAME_PATTERN.fullmatch(candidate):
                    c.staff_full_name = candidate
                break

            if HEBREW_NAME_PATTERN.fullmatch(stripped):
                c.staff_full_name = stripped
            break

    return c


# ======================================================================
# 4. TEXT-STRUCTURE PARSING
# ======================================================================

@dataclass
class ParsedWord:
    text: str
    normalized: str
    position: int
    line_num: int
    page_num: int = 1

@dataclass
class ParsedSentence:
    sentence_num: int
    start_line: int
    end_line: int
    text: str
    words: List[ParsedWord] = field(default_factory=list)

@dataclass
class ParsedParagraph:
    paragraph_num: int
    start_line: int
    end_line: int
    sentences: List[ParsedSentence] = field(default_factory=list)


def split_sentences(text: str) -> List[str]:
    _SENTENCE_BOUNDARY = re.compile(rf"([.!?])\s+(?=[A-Z{HE}])|([.!?])$")
    sentences = []
    last = 0
    for m in _SENTENCE_BOUNDARY.finditer(text):
        sentences.append(text[last:m.end()].strip())
        last = m.end()
    if last < len(text):
        sentences.append(text[last:].strip())
    return [s for s in sentences if s]


def tokenize_words(sentence_text: str) -> List[str]:
    # תאריך (DD/MM/YYYY) ושעה (HH:MM) נלכדים כטוקן אחד שלם, *לפני*
    # החלופה הכללית של מספרים בודדים - אחרת "02/01/2024" היה מתפרק
    # לשלוש מילים נפרדות ("02", "01", "2024"), ו-"08:45" לשתיים
    # ("08", "45"). כיוון שמשחזרים את הטקסט מהאינדקס בלבד (מילים
    # מחוברות ברווח, בלי הפרדות המקור), פיצול כזה גורם לאובדן ה-"/"
    # וה-":" בתצוגת "מסמך מלא" - ולא ניתן להשלים אותם בדיעבד כי אין
    # שום עמודה שזוכרת איזה מפריד היה בין שני מספרים.
    _WORD_TOKEN = re.compile(
        r"\d{1,2}/\d{1,2}/\d{2,4}"
        r"|\d{1,2}:\d{2}"
        rf"|[A-Za-z{HE}]+(?:['\"\u05F3\u05F4\-][A-Za-z{HE}]+)*"
        r"|\d+"
    )
    return _WORD_TOKEN.findall(sentence_text)


def normalize(word: str) -> str:
    return word.lower()


def build_text_hierarchy(lines: List[str]) -> List[ParsedParagraph]:
    title_idx = -1
    birth_date_idx = -1

    for i, line in enumerate(lines):
        if "אישור לידה" in line:
            title_idx = i
        if BIRTH_DATETIME.search(line):
            birth_date_idx = i

    clerk_idx = len(lines)
    if birth_date_idx != -1:
        for i in range(birth_date_idx + 1, len(lines)):
            if lines[i].strip():
                clerk_idx = i
                break

    paragraphs_dict = {
        1: ParsedParagraph(1, 1, title_idx if title_idx > 0 else 1),
        2: ParsedParagraph(2, max(title_idx + 1, 1), clerk_idx),
        3: ParsedParagraph(3, clerk_idx + 1, len(lines))
    }

    def get_para_num(idx: int) -> int:
        if idx < title_idx: return 1
        if idx < clerk_idx: return 2
        return 3

    global_sentence_num = 1
    global_word_pos = 1

    for i, line in enumerate(lines):
        line_text = line.strip()
        if not line_text:
            continue

        line_num = i + 1
        para_num = get_para_num(i)

        sentence_texts = split_sentences(line_text)

        for s_text in sentence_texts:
            sentence = ParsedSentence(
                sentence_num=global_sentence_num,
                start_line=line_num,
                end_line=line_num,
                text=s_text
            )

            words = tokenize_words(s_text)
            for w in words:
                sentence.words.append(ParsedWord(
                    text=w,
                    normalized=normalize(w),
                    position=global_word_pos,
                    line_num=line_num
                ))
                global_word_pos += 1

            paragraphs_dict[para_num].sentences.append(sentence)
            global_sentence_num += 1

    return [p for p in paragraphs_dict.values() if p.sentences]


# ======================================================================
# 5. UPSERT HELPERS
# ======================================================================

def get_or_create_hospital(cursor, name: Optional[str], city: Optional[str]) -> int:
    cursor.execute(
        """
        SELECT HOSPITAL_ID FROM HOSPITAL
        WHERE HOSPITAL_NAME = :1 AND NVL(CITY, '~') = NVL(:2, '~')
        """,
        [name, city],
    )
    row = cursor.fetchone()
    if row:
        return row[0]

    hosp_id_var = cursor.var(int)
    cursor.execute(
        """
        INSERT INTO HOSPITAL (HOSPITAL_NAME, CITY)
        VALUES (:1, :2)
        RETURNING HOSPITAL_ID INTO :3
        """,
        [name, city, hosp_id_var],
    )
    return hosp_id_var.getvalue()[0]


def get_or_create_staff(cursor, full_name: Optional[str]) -> int:
    cursor.execute(
        "SELECT STAFF_ID FROM STAFF WHERE NVL(FULL_NAME, '~') = NVL(:1, '~')",
        [full_name],
    )
    row = cursor.fetchone()
    if row:
        return row[0]

    staff_id_var = cursor.var(int)
    cursor.execute(
        """
        INSERT INTO STAFF (FULL_NAME)
        VALUES (:1)
        RETURNING STAFF_ID INTO :2
        """,
        [full_name, staff_id_var],
    )
    return staff_id_var.getvalue()[0]


def get_or_create_mother(cursor, mother_id: int, full_name: Optional[str],
                          hospitalization_id: Optional[int]) -> int:
    cursor.execute("SELECT MOTHER_ID FROM MOTHER WHERE MOTHER_ID = :1", [mother_id])
    row = cursor.fetchone()
    if row:
        return row[0]

    cursor.execute(
        """
        INSERT INTO MOTHER (MOTHER_ID, FULL_NAME, HOSPITALIZATION_ID)
        VALUES (:1, :2, :3)
        """,
        [mother_id, full_name, hospitalization_id],
    )
    return mother_id


def is_duplicate_certificate(cursor, cert: ParsedCertificate) -> Dict[str, Any]:
    """
    מוודאת שכל שדות החובה קיימים ושהנתונים תקינים (כולל אורכים מדויקים:
    ת.ז אמא/ילוד = 9 ספרות בדיוק, מספר אשפוז = 8 ספרות בדיוק).

    בדיקת הכפילות/תקינות מתייחסת לת.ז הילוד כמפתח הקובע, כי הוא ה-
    PRIMARY KEY של טבלת NEWBORN (ולא ניתן ששני ילודים שונים יחלקו אותה
    ת.ז), ומשווה אותו מול ת.ז האם שכבר משויכת אליו במסד הנתונים (אם יש):

      1. ת.ז ילוד כבר קיימת במערכת + משויכת לאותה ת.ז אמא בדיוק
         -> כפילות אמיתית (אותה תעודה נטענה כבר) -> "duplicate", מדלגים.
      2. ת.ז ילוד כבר קיימת במערכת, אבל משויכת לת.ז אמא *אחרת*
         -> נתונים לא עקביים (לא יכול להיות אותו ילוד עם שתי אמהות
         שונות) -> "error", לא נטען ולא מדלגים בשקט.
      3. ת.ז אמא כבר קיימת במערכת, אבל ת.ז הילוד חדשה
         -> תקין לגמרי (לאותה אמא יכולות להיות כמה לידות/ילדים שונים)
         -> ממשיכים רגיל; get_or_create_mother ישתמש ברשומת האם הקיימת.
    """
    # 1. בדיקת קיום שדות חובה
    if not cert.admission_number:
        return {"status": "error", "message": "מסמך לא תקין: חסר מספר אשפוז"}
    if not cert.mother_id_number or not cert.newborn_id_number:
        return {"status": "error", "message": "מסמך לא תקין: חסרה תעודת זהות של האם או הילוד"}

    # 2. בדיקת אורך תקין: תעודות זהות (בדיוק 9 ספרות) ומספר אשפוז (בדיוק 8 ספרות)
    if len(cert.mother_id_number) != 9:
        return {"status": "error", "message": f"מסמך לא תקין: תעודת הזהות של האם ({cert.mother_id_number}) אינה באורך 9 ספרות."}
    if len(cert.newborn_id_number) != 9:
        return {"status": "error", "message": f"מסמך לא תקין: תעודת הזהות של הילוד ({cert.newborn_id_number}) אינה באורך 9 ספרות."}
    if len(cert.admission_number) != 8:
        return {"status": "error", "message": f"מסמך לא תקין: מספר האשפוז ({cert.admission_number}) אינו באורך 8 ספרות."}

    # 3. המרה למספרים ובדיקת תקינות (לוודא שאין אותיות או תווים מוזרים)
    try:
        mother_id = int(cert.mother_id_number)
        newborn_id = int(cert.newborn_id_number)
        admission_num = int(cert.admission_number)
    except ValueError:
        return {"status": "error", "message": "מסמך לא תקין: מספרי ת.ז או אשפוז חייבים להכיל ספרות בלבד"}

    # 4. בדיקת ת.ז הילוד מול מה שכבר קיים במערכת (ראו כלל 1/2 בתיעוד למעלה)
    cursor.execute("SELECT MOTHER_ID FROM NEWBORN WHERE NEWBORN_ID = :1", [newborn_id])
    row = cursor.fetchone()
    if row:
        existing_mother_id = row[0]
        if existing_mother_id == mother_id:
            return {"status": "duplicate", "message": "כפילות: שילוב ת.ז האם והילוד כבר קיים במערכת"}
        return {
            "status": "error",
            "message": (
                f"אי-התאמה בנתונים: ת.ז הילוד ({newborn_id}) כבר קיימת במערכת "
                f"ומשויכת לאם אחרת (ת.ז {existing_mother_id}), ולא לאם המצוינת "
                f"במסמך זה (ת.ז {mother_id})."
            ),
        }

    # 5. ת.ז האם עשויה כבר להיות קיימת (לידה נוספת לאותה אם) - זה תקין,
    #    לא נבדק כאן כלל: get_or_create_mother ישתמש ברשומה הקיימת.
    return {
        "status": "ok",
        "mother_id": mother_id,
        "newborn_id": newborn_id,
        "admission_num": admission_num,
    }

# ======================================================================
# 6. שירות טעינה יחיד למסמך בודד - "טעינת מסמכים" (הפונקציה הראשונה
#    ברשימת השירותים הנדרשים באפיון). מחולצת החוצה כדי שאפשר לקרוא לה
#    גם מ-main() (טעינת אצווה על תיקייה שלמה) וגם מ-cli_ui.py (טעינת
#    מסמך בודד/תיקייה מתוך הממשק האינטראקטיבי עצמו) - בלי לשכפל קוד.
#
#    מחזירה dict עם תוצאת הטעינה: הצלחה/כפילות/שגיאה, ומידע רלוונטי,
#    כדי שכל קורא (CLI batch או UI אינטראקטיבי) יציג את התוצאה בסגנון
#    המתאים לו.
# ======================================================================

def load_certificate_file(connection, cursor, file_path: str) -> Dict[str, Any]:
    """
    טוען קובץ תעודת לידה בודד למסד הנתונים: קורא, מפרסר, בודק כפילות,
    ואם לא כפילות - מכניס לכל הטבלאות (כולל פירוק לפסקאות/משפטים/
    מילים) ומבצע commit. במקרה של שגיאה - מבצע rollback ומחזיר את
    השגיאה בלי להעלות חריגה (כך שקריאה על תיקייה שלמה יכולה להמשיך
    לקובץ הבא).

    מחזירה dict אחד מתוך שלוש הצורות:
      {"status": "success", "certificate_id": ..., "words_inserted": ...}
      {"status": "duplicate"}
      {"status": "error", "message": "..."}
    """
    filename = os.path.basename(file_path)
    try:
        with open(file_path, encoding="utf-8") as f:
            lines = f.read().splitlines()

        cert = parse_structured(lines)
        cert.file_path = filename
        hierarchy = build_text_hierarchy(lines)

        # ביצוע בדיקות תקינות וכפילות מורחבות
        validation = is_duplicate_certificate(cursor, cert)        
        if validation["status"] == "error":
            return {"status": "error", "message": validation["message"]}
        if validation["status"] == "duplicate":
            return {"status": "duplicate"}
            
        # משיכת הנתונים המאומתים
        mother_id = validation["mother_id"]
        newborn_id = validation["newborn_id"]
        admission_num = validation["admission_num"]

        hospital_id = get_or_create_hospital(cursor, cert.hospital_name_he, cert.city)
        staff_id = get_or_create_staff(cursor, cert.staff_full_name)
        mother_id = get_or_create_mother(cursor, mother_id, cert.mother_full_name, admission_num)

        cursor.execute("""
            INSERT INTO NEWBORN (NEWBORN_ID, MOTHER_ID, GENDER, BIRTH_DATE, BIRTH_TIME)
            VALUES (:1, :2, :3, :4, :5)
        """, [newborn_id, mother_id, cert.newborn_gender, cert.birth_date, cert.birth_time])

        cert_id_var = cursor.var(int)
        cursor.execute("""
            INSERT INTO BIRTH_CERTIFICATE
            (FILE_PATH, ISSUE_DATE, HOSPITAL_ID, STAFF_ID, NEWBORN_ID, MOTHER_ID)
            VALUES (:1, :2, :3, :4, :5, :6)
            RETURNING CERTIFICATE_ID INTO :7
        """, [cert.file_path, cert.issue_date, hospital_id, staff_id, newborn_id, mother_id, cert_id_var])
        certificate_id = cert_id_var.getvalue()[0]

        word_cache = {}
        words_inserted = 0

        for para in hierarchy:
            para_id_var = cursor.var(int)
            cursor.execute("""
                INSERT INTO PARAGRAPH_T (CERTIFICATE_ID, PARAGRAPH_NUM, START_LINE, END_LINE)
                VALUES (:1, :2, :3, :4)
                RETURNING PARAGRAPH_ID INTO :5
            """, [certificate_id, para.paragraph_num, para.start_line, para.end_line, para_id_var])
            para_id = para_id_var.getvalue()[0]

            for sent in para.sentences:
                sent_id_var = cursor.var(int)
                cursor.execute("""
                    INSERT INTO SENTENCE (CERTIFICATE_ID, PARAGRAPH_ID, SENTENCE_NUM, START_LINE, END_LINE)
                    VALUES (:1, :2, :3, :4, :5)
                    RETURNING SENTENCE_ID INTO :6
                """, [certificate_id, para_id, sent.sentence_num, sent.start_line, sent.end_line, sent_id_var])
                sent_id = sent_id_var.getvalue()[0]

                for word in sent.words:
                    word_text = word.text

                    if word_text not in word_cache:
                        cursor.execute("SELECT WORD_ID FROM WORDS WHERE WORD_TEXT = :1", [word_text])
                        row = cursor.fetchone()
                        if row:
                            word_id = row[0]
                        else:
                            w_id_var = cursor.var(int)
                            cursor.execute("""
                                INSERT INTO WORDS (WORD_TEXT, NORMALIZED_TEXT)
                                VALUES (:1, :2)
                                RETURNING WORD_ID INTO :3
                            """, [word_text, word.normalized, w_id_var])
                            word_id = w_id_var.getvalue()[0]
                        word_cache[word_text] = word_id

                    word_id = word_cache[word_text]

                    cursor.execute("""
                        INSERT INTO WORD_OCCURRENCE (
                            CERTIFICATE_ID, SENTENCE_ID, PARAGRAPH_ID, WORD_ID,
                            WORD_POSITION, LINE_NUM, PAGE_NUM, SENTENCE_NUM, PARAGRAPH_NUM
                        ) VALUES (:1, :2, :3, :4, :5, :6, :7, :8, :9)
                    """, [
                        certificate_id, sent_id, para_id, word_id,
                        word.position, word.line_num, word.page_num,
                        sent.sentence_num, para.paragraph_num
                    ])
                    words_inserted += 1

        connection.commit()
        return {
            "status": "success",
            "certificate_id": certificate_id,
            "words_inserted": words_inserted,
        }

    except Exception as e:
        connection.rollback()
        error_msg = str(e)
        
        # תרגום שגיאות פייתון ואורקל נפוצות לעברית ברורה
        if "ORA-00001" in error_msg:
            error_msg = "שגיאה: קובץ בשם הזה כבר קיים במערכת (או שיש נתון כפול אחר)."
        elif "takes" in error_msg and "positional arguments" in error_msg:
            error_msg = "שגיאה פנימית בקוד: הועבר מספר שגוי של נתונים לפונקציה."
        elif "ORA-" in error_msg:
            error_msg = f"שגיאת מסד נתונים כללית: {error_msg}"
        elif "No such file or directory" in error_msg:
            error_msg = "שגיאה: הקובץ לא נמצא בנתיב המבוקש."
        else:
            # עטיפת השגיאה בטקסט עברי כדי שהכיווניות בממשק תשמר מימין לשמאל
            error_msg = f"שגיאת מערכת כללית: {error_msg}"
            
        return {"status": "error", "message": error_msg}

# ======================================================================
# 7. MAIN - BATCH PROCESSING (ניהול אוטומטי מבוסס תיקיות)
# ======================================================================
def main():
    # הקובץ עבר לתוך server/services/, אז תיקיית ה-data של הפרויקט
    # (server/data) נמצאת רמה אחת מעל התיקייה הנוכחית
    SERVICES_DIR = os.path.dirname(os.path.abspath(__file__))
    SERVER_DIR = os.path.dirname(SERVICES_DIR)
    DATA_DIR = os.path.join(SERVER_DIR, "data")

    INBOX = os.path.join(DATA_DIR, "inbox")
    PROCESSED = os.path.join(DATA_DIR, "processed")
    ERRORS = os.path.join(DATA_DIR, "errors")

    for folder in [INBOX, PROCESSED, ERRORS]:
        os.makedirs(folder, exist_ok=True)

    txt_files = glob.glob(os.path.join(INBOX, "*.txt"))

    if not txt_files:
        print(f"אין קבצי תעודות חדשים בתיקיית ההמתנה: {INBOX}")
        return

    print(f"📂 נמצאו {len(txt_files)} קבצים חדשים ב-inbox. מתחיל בעיבוד...")

    # פרטי החיבור נטענים מ-server/.env (ראו server/config/db.py) ולא
    # כתובים כאן בקוד - כדי שלא יהיה סוד קשיח בתוך קובץ שעלול לעלות ל-git
    from server.config.db import DB_USER, DB_PASSWORD, DB_DSN

    success_count = duplicate_count = error_count = 0

    print("מתחבר למסד הנתונים...")
    try:
        with oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN) as connection:
            with connection.cursor() as cursor:
                print("התחברנו בהצלחה! מתחיל להריץ את הקבצים...\n" + "-" * 40)

                for file_path in txt_files:
                    filename = os.path.basename(file_path)
                    print(f"📄 מעבד: {filename}...", end=" ")

                    result = load_certificate_file(connection, cursor, file_path)

                    if result["status"] == "success":
                        success_count += 1
                        shutil.move(file_path, os.path.join(PROCESSED, filename))
                        print(f"✅ הצליח! ({result['words_inserted']} מילים) -> הועבר ל-processed")
                    elif result["status"] == "duplicate":
                        duplicate_count += 1
                        shutil.move(file_path, os.path.join(PROCESSED, filename))
                        print("⚠️ כפילות (דולג) -> הועבר ל-processed")
                    else:
                        error_count += 1
                        shutil.move(file_path, os.path.join(ERRORS, filename))
                        print(f"❌ נכשל: {result['message']} -> הועבר ל-errors")

                print("-" * 40)
                print("📊 סיכום הריצה:")
                print(f"הוכנסו בהצלחה: {success_count}")
                print(f"כפילויות (הועברו ל-processed): {duplicate_count}")
                print(f"שגיאות (הועברו ל-errors): {error_count}")
                print("-" * 40)

    except oracledb.Error as e:
        print(f"שגיאת מסד נתונים: {e}")

if __name__ == "__main__":
    main()
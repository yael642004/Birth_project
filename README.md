# מערכת קונקורדנציה - תעודות לידה

מערכת לניהול, חיפוש, אינדוקס וניתוח של תעודות לידה. בדיוק כמו
בפרויקט הדוגמה (Engagement CMS), המערכת מחולקת לשני חלקים נפרדים
שמדברים רק דרך HTTP:

- **שרת** (`server/` — Python + Flask + Oracle) — מפרק קבצי טקסט,
  שומר למסד הנתונים, וחושף API.
- **לקוח** (`client/` — Tkinter Desktop) — ממשק המשתמש. **לא נוגע
  ב-Oracle בעצמו** — כל פעולה עוברת דרך `client/api_client.py` בבקשת
  HTTP אל השרת, בדיוק כמו ש-`core.js` בפרויקט הדוגמה מדבר רק עם
  `http://localhost:3000/api` ולא עם PostgreSQL ישירות.

```text
.
├── server/
│   ├── app.py                 - נקודת הכניסה (מקביל ל-server.js)
│   ├── requirements.txt
│   ├── .env.example
│   ├── config/
│   │   └── db.py              - חיבור Oracle, קורא מ-.env
│   ├── services/               - הלוגיקה העסקית (פרסור, שאילתות)
│   │   ├── Birth_parser.py
│   │   ├── query_service.py
│   │   ├── group_phrase_service.py
│   │   └── stats_service.py
│   ├── controllers/            - הופכים בקשת HTTP לקריאת service + JSON
│   ├── routes/
│   │   └── api.py              - כל ה-URL-ים תחת /api
│   ├── watcher.py              - סורק server/data/inbox ברקע
│   └── data/
│       ├── inbox/
│       ├── processed/
│       └── errors/
├── client/
│   ├── api_client.py           - עטיפת HTTP (מקביל ל-core.js/logic.js)
│   ├── gui_app.py               - ה-GUI עצמו
│   └── requirements.txt
└── sql/
    ├── Tabels_script.sql
    └── tuning_demo.sql
```

## התקנה

מתיקיית השורש של הפרויקט:

```bash
pip install -r server/requirements.txt
pip install -r client/requirements.txt
```

## הגדרת סביבה (Server)

בתיקיית `server/` העתיקי את `.env.example` לקובץ `.env` ומלאי ערכים
אמיתיים:

```env
ORACLE_USER=concordance_user
ORACLE_PASSWORD=הסיסמה_האמיתית_שלך
ORACLE_HOST=localhost
ORACLE_PORT=1521
ORACLE_SERVICE=XE
PORT=5000
```

קובץ ה-`.env` עצמו לא עולה ל-git (ראו `.gitignore`) - כך שהסיסמה
לא נחשפת אם מעלים את הפרויקט ל-GitHub.

## הרצה

**שלב 1 — להריץ את השרת** (מתיקיית השורש):

```bash
python -m server.app
```

השרת יאזין על `http://localhost:5000`, וה-API תחת
`http://localhost:5000/api`. בנוסף, השרת מריץ ברקע Watcher על
`server/data/inbox` - כל קובץ `.txt` שמונח שם מעובד אוטומטית ועובר
ל-`processed` או `errors` בהתאם לתוצאה.

**שלב 2 — לפתוח את הלקוח** (בטרמינל נפרד, מתיקיית השורש):

```bash
python -m client.gui_app
```

הלקוח בודק בעליה שהשרת מגיב (`GET /api/health`) ואז פותח את הממשק.

## נקודות קצה מרכזיות ב-API

- `POST /api/certificates/load` — העלאת קובץ/י טקסט לעיבוד.
- `GET  /api/certificates/search` — חיפוש תעודות לפי נתונים/מילה.
- `GET  /api/certificates/<id>/stats` — סטטיסטיקת תעודה בודדת.
- `GET  /api/words` , `/context` , `/index` , `/locate` , `/frequency`
- `GET/POST /api/groups` , `/api/groups/<id>/words` , `/index`
- `GET/POST /api/phrases` , `/search` , `/<id>/occurrences`
- `GET  /api/stats/word-chars` , `/sentence/<id>` , `/paragraph/<id>` , `/page` , `/global`
- `GET  /api/stats/tuning-comparison` — השוואת ביצועים עם/בלי אינדקס (הנושא הנוסף בפרויקט).

## תקלות נפוצות

- **הלקוח לא מצליח להתחבר לשרת** — ודאי שהרצת קודם `python -m server.app`,
  ושה-`API_BASE_URL` ב-`client/api_client.py` הוא `http://localhost:5000/api`.
- **שגיאת חיבור ל-DB בשרת** — בדקי את `server/.env`, ושה-Oracle Listener פעיל.
- **טעינת קובץ נכשלת** — ודאי שהקובץ בפורמט `.txt`.

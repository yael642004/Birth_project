-- ======================================================================
-- tuning_demo.sql
-- ======================================================================
-- הנושא המיוחד הנדרש בפרויקט: "כוונון - התייחסות לביצועי המערכת".
-- מדגים השוואה ישירה של ביצועי שאילתה, עם ובלי אינדקס, כפי שנדרש
-- באפיון: "לתת הצגה השוואתית של ביצועי המערכת, עם ובלי ההיבטים
-- שיישמתם".
--
-- השאילתה שנבחרה להדגמה: איתור כל המופעים של מילה מסוימת בתוך תעודה
-- ספציפית - זו בדיוק השאילתה שמאחורי get_word_index() ב-
-- query_service.py, ומשתמשת באינדקס IDX_WO_WORD_CERT על
-- WORD_OCCURRENCE(WORD_ID, CERTIFICATE_ID).
--
-- הרצה: sqlplus concordance_user/הססמא שלנו@10.0.0.1:1521/XE @tuning_demo.sql
-- ======================================================================

SET TIMING ON
SET AUTOTRACE ON EXPLAIN STATISTICS
SET LINESIZE 200
SET PAGESIZE 100

-- ----------------------------------------------------------------------
-- שלב 0 (אופציונלי): הגדלת נפח הנתונים לצורך הדגמה משכנעת יותר.
-- הרצה חד-פעמית בלבד - מוסיף מופעי מילים סינתטיים (לא פוגע בנתונים
-- האמיתיים, ומוגדר בבירור כך שקל למחוק בסוף עם ה-DELETE שבתחתית).
-- ----------------------------------------------------------------------
PROMPT === שלב 0: הגדלת נפח נתונים לצורך הדגמה (אופציונלי) ===

DECLARE
    v_cert_id     NUMBER;
    v_word_id     NUMBER;
    v_para_id     NUMBER;
    v_sent_id     NUMBER;
BEGIN
    -- לוקחים תעודה, פסקה, משפט ומילה קיימים אמיתיים, ומשכפלים סביבם
    -- הרבה מופעים סינתטיים כדי לדמות מאגר גדול יותר.
    SELECT CERTIFICATE_ID INTO v_cert_id FROM BIRTH_CERTIFICATE FETCH FIRST 1 ROWS ONLY;
    SELECT PARAGRAPH_ID INTO v_para_id FROM PARAGRAPH_T WHERE CERTIFICATE_ID = v_cert_id FETCH FIRST 1 ROWS ONLY;
    SELECT SENTENCE_ID INTO v_sent_id FROM SENTENCE WHERE CERTIFICATE_ID = v_cert_id FETCH FIRST 1 ROWS ONLY;
    SELECT WORD_ID INTO v_word_id FROM WORDS FETCH FIRST 1 ROWS ONLY;

    FOR i IN 1..50000 LOOP
        INSERT INTO WORD_OCCURRENCE (
            CERTIFICATE_ID, SENTENCE_ID, PARAGRAPH_ID, WORD_ID,
            WORD_POSITION, LINE_NUM, PAGE_NUM, SENTENCE_NUM, PARAGRAPH_NUM
        ) VALUES (
            v_cert_id, v_sent_id, v_para_id, v_word_id,
            9000000 + i, 1, 1, 1, 1
        );
    END LOOP;
    COMMIT;
    DBMS_OUTPUT.PUT_LINE('נוספו 50,000 מופעים סינתטיים לצורך הדגמת כוונון.');
END;
/

-- ----------------------------------------------------------------------
-- שלב 1: מסירים את האינדקס הרלוונטי, ומריצים את השאילתה "בלי אינדקס"
-- ----------------------------------------------------------------------
PROMPT === שלב 1: השאילתה בלי אינדקס (Full Table Scan צפוי) ===

DROP INDEX IDX_WO_WORD_CERT;

SELECT wo.WORD_POSITION, wo.LINE_NUM, wo.SENTENCE_NUM, wo.PARAGRAPH_NUM
FROM WORD_OCCURRENCE wo
WHERE wo.WORD_ID = (SELECT WORD_ID FROM WORDS FETCH FIRST 1 ROWS ONLY)
  AND wo.CERTIFICATE_ID = (SELECT CERTIFICATE_ID FROM BIRTH_CERTIFICATE FETCH FIRST 1 ROWS ONLY);

-- ----------------------------------------------------------------------
-- שלב 2: יוצרים מחדש את האינדקס, ומריצים בדיוק את אותה שאילתה שוב
-- ----------------------------------------------------------------------
PROMPT === שלב 2: יוצרים מחדש את האינדקס ===

CREATE INDEX IDX_WO_WORD_CERT ON WORD_OCCURRENCE(WORD_ID, CERTIFICATE_ID);

PROMPT === שלב 3: אותה שאילתה בדיוק, עם אינדקס (INDEX RANGE SCAN צפוי) ===

SELECT wo.WORD_POSITION, wo.LINE_NUM, wo.SENTENCE_NUM, wo.PARAGRAPH_NUM
FROM WORD_OCCURRENCE wo
WHERE wo.WORD_ID = (SELECT WORD_ID FROM WORDS FETCH FIRST 1 ROWS ONLY)
  AND wo.CERTIFICATE_ID = (SELECT CERTIFICATE_ID FROM BIRTH_CERTIFICATE FETCH FIRST 1 ROWS ONLY);

-- ----------------------------------------------------------------------
-- מה לצפות לראות בהשוואה (למסמך הכתוב / למצגת):
--   שלב 1 (בלי אינדקס): TABLE ACCESS FULL על WORD_OCCURRENCE,
--     "consistent gets" גבוה משמעותית, וזמן ריצה גבוה יותר -
--     במיוחד בולט עכשיו עם 50,000 השורות הסינתטיות מהשלב הראשון.
--   שלב 3 (עם אינדקס): INDEX RANGE SCAN על IDX_WO_WORD_CERT ואז
--     TABLE ACCESS BY INDEX ROWID, עם "consistent gets" נמוך משמעותית
--     וזמן ריצה קצר בהרבה - למרות שהשאילתה זהה לחלוטין.
-- ----------------------------------------------------------------------

SET AUTOTRACE OFF
SET TIMING OFF

-- ----------------------------------------------------------------------
-- ניקוי: מחיקת הנתונים הסינתטיים שנוספו בשלב 0 (זיהוי לפי WORD_POSITION
-- החריג ששימש רק להדגמה הזו - 9,000,001 ומעלה)
-- ----------------------------------------------------------------------
PROMPT === ניקוי נתוני ההדגמה ===

DELETE FROM WORD_OCCURRENCE WHERE WORD_POSITION >= 9000001;
COMMIT;

PROMPT === הדגמת הכוונון הסתיימה ===
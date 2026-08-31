-- Special project topic: "Tuning - System Performance Consideration".
-- Demonstrates a direct comparison of query performance, with and without an index,
-- as required by the specification: "Provide a comparative presentation of 
-- system performance, with and without the aspects you implemented".
--
-- Selected query for demonstration: Locating all occurrences of a specific word 
-- within a specific certificate - precisely the query behind get_word_index() 
-- in query_service.py, utilizing the IDX_WO_WORD_CERT index on 
-- WORD_OCCURRENCE(WORD_ID, CERTIFICATE_ID).
--
-- Execution: sqlplus concordance_user/our_password@10.0.0.1:1521/XE @tuning_demo.sql

SET TIMING ON
SET AUTOTRACE ON EXPLAIN STATISTICS
SET LINESIZE 200
SET PAGESIZE 100

-- Step 0 (Optional): Increase data volume for a more compelling demonstration.
-- One-time execution only - adds synthetic word occurrences (does not affect 
-- real data, and clearly structured for easy cleanup via DELETE at the bottom).

PROMPT === Step 0: Increase data volume for tuning demonstration (Optional) ===

DECLARE
    v_cert_id     NUMBER;
    v_word_id     NUMBER;
    v_para_id     NUMBER;
    v_sent_id     NUMBER;
BEGIN
    -- Takes an existing real certificate, paragraph, sentence, and word, 
    -- and replicates synthetic occurrences around them to simulate a larger dataset.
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
    DBMS_OUTPUT.PUT_LINE('Added 50,000 synthetic occurrences for tuning demonstration.');
END;
/

-- Step 1: Drop the relevant index and execute the query "without an index"

PROMPT === Step 1: Query without an index (Full Table Scan expected) ===

DROP INDEX IDX_WO_WORD_CERT;

SELECT wo.WORD_POSITION, wo.LINE_NUM, wo.SENTENCE_NUM, wo.PARAGRAPH_NUM
FROM WORD_OCCURRENCE wo
WHERE wo.WORD_ID = (SELECT WORD_ID FROM WORDS FETCH FIRST 1 ROWS ONLY)
  AND wo.CERTIFICATE_ID = (SELECT CERTIFICATE_ID FROM BIRTH_CERTIFICATE FETCH FIRST 1 ROWS ONLY);

-- Step 2: Recreate the index and execute the exact same query again

PROMPT === Step 2: Recreating the index ===

CREATE INDEX IDX_WO_WORD_CERT ON WORD_OCCURRENCE(WORD_ID, CERTIFICATE_ID);

PROMPT === Step 3: Exact same query, with an index (INDEX RANGE SCAN expected) ===

SELECT wo.WORD_POSITION, wo.LINE_NUM, wo.SENTENCE_NUM, wo.PARAGRAPH_NUM
FROM WORD_OCCURRENCE wo
WHERE wo.WORD_ID = (SELECT WORD_ID FROM WORDS FETCH FIRST 1 ROWS ONLY)
  AND wo.CERTIFICATE_ID = (SELECT CERTIFICATE_ID FROM BIRTH_CERTIFICATE FETCH FIRST 1 ROWS ONLY);

-- What to expect in the comparison (for the written document / presentation):
--   Step 1 (Without index): TABLE ACCESS FULL on WORD_OCCURRENCE,
--     significantly higher "consistent gets", and higher execution time -
--     especially prominent now with the 50,000 synthetic rows from Step 0.
--   Step 3 (With index): INDEX RANGE SCAN on IDX_WO_WORD_CERT followed by
--     TABLE ACCESS BY INDEX ROWID, with a significantly lower "consistent gets"
--     and much faster execution time - despite the query being identical.

SET AUTOTRACE OFF
SET TIMING OFF

-- Cleanup: Deleting the synthetic data added in Step 0 (identified by 
-- the anomalous WORD_POSITION used exclusively for this demo - 9,000,001 and above)

PROMPT === Cleaning up demo data ===

DELETE FROM WORD_OCCURRENCE WHERE WORD_POSITION >= 9000001;
COMMIT;

PROMPT === Tuning demonstration completed ===
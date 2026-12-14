-- Java doc ket qua qua HTTP; match_run va rerank_* van luu lich su.
DROP TABLE cv_bm25_doc;
DROP TABLE bertscore_token_cache;
DROP TABLE bertscore_pair_cache;
DROP TABLE cv_bullet_vector;
DROP TABLE match_result;
ALTER TABLE cv DROP COLUMN doc_text;
ALTER TABLE cv_vector DROP COLUMN sparse;
ALTER TABLE jd_vector DROP COLUMN bm25_query_tokens, DROP COLUMN sparse;
ALTER TABLE jd_responsibility DROP COLUMN dense;
ALTER TABLE rerank_feature DROP COLUMN detail_json, DROP COLUMN gate_cap;

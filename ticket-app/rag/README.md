# Repair guidance

1. Add `PINECONE_API_KEY` and `GEMINI_API_KEY` to `ticket-app/.env`. A clean checkout can copy [the template](../.env.example).
2. Run or restart the app from `ticket-app` so it reads the keys. Sign in as an admin or as the staff member assigned to the ticket, then call `POST /tickets/{id}/suggest`.

[rag-upsert.ipynb](rag-upsert.ipynb) split the five [source documents](../../NexCrest_AI_ML_Trainer_Test/knowledge_base) into titled sections at blank lines, with variable chunk sizes and zero overlap. The API reads the existing cosine index `support-guides` and namespace `support_docs`. It embeds the ticket complaint and summary with `gemini-embedding-2` at 3,072 dimensions, matching the notebook.

The query retrieves up to five matches. A chunk qualifies when its score meets `RAG_MIN_SCORE` (initially 0.35), its filename is in the supplied set, and its topic shares an issue term with the query. The shared-term check helps reject high-scoring but unrelated results, and may miss complaints phrased very differently from the source. Tune the cutoff using examples from your live index.

Gemini generates guidance with chunk IDs and supporting quotes. The API checks those references, then saves the guidance and the referenced filenames to the ticket. If generation fails with matching evidence already available, the response returns excerpts with `ai_mode="retrieval_only"`. If evidence is insufficient, the response is exactly `No answer found in knowledge base` with an empty source list. Provider requests use `RAG_TIMEOUT_SECONDS` as their per-operation timeout.

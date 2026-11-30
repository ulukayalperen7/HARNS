ALTER TABLE chat_turns RENAME TO chat_turns_copy;
CREATE TABLE chat_turns (
    turn_id TEXT PRIMARY KEY NOT NULL,
    conversation_id TEXT NOT NULL REFERENCES chat_conversations(conversation_id),
    position INTEGER NOT NULL CHECK(position >= 1),
    status TEXT NOT NULL CHECK(status IN ('active', 'completed', 'stopped', 'failed', 'interrupted')),
    prompt TEXT NOT NULL CHECK(length(CAST(prompt AS BLOB)) BETWEEN 1 AND 16384),
    answer TEXT CHECK(length(CAST(answer AS BLOB)) BETWEEN 1 AND 16384),
    runtime TEXT NOT NULL CHECK(runtime IN ('mlx', 'ollama', 'remote_study')),
    model TEXT NOT NULL CHECK(length(model) BETWEEN 1 AND 512),
    context TEXT NOT NULL CHECK(json_valid(context) AND length(context) <= 512),
    cited_run_ids TEXT NOT NULL
        CHECK(json_valid(cited_run_ids) AND length(cited_run_ids) <= 512),
    routing_receipt_id TEXT,
    created_at TEXT NOT NULL,
    finished_at TEXT,
    UNIQUE(conversation_id, position),
    CHECK((status = 'active') = (finished_at IS NULL)),
    CHECK((status = 'completed') = (answer IS NOT NULL))
);
INSERT INTO chat_turns (
    turn_id, conversation_id, position, status, prompt, answer, runtime, model,
    context, cited_run_ids, created_at, finished_at
) SELECT turn_id, conversation_id, position, status, prompt, answer, runtime, model,
    context, cited_run_ids, created_at, finished_at FROM chat_turns_copy;
DROP TABLE chat_turns_copy;
CREATE UNIQUE INDEX chat_active_generation ON chat_turns(status) WHERE status = 'active';
CREATE INDEX chat_completed_history ON chat_turns(conversation_id, position DESC)
    WHERE status = 'completed';

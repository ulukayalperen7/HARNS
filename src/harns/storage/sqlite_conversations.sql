CREATE TABLE chat_conversations (
    conversation_id TEXT PRIMARY KEY NOT NULL,
    title TEXT NOT NULL CHECK(length(title) BETWEEN 1 AND 120),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    context TEXT NOT NULL CHECK(json_valid(context) AND length(context) <= 512)
);
CREATE INDEX chat_conversation_order
    ON chat_conversations(updated_at DESC, conversation_id DESC);
CREATE TABLE chat_selection (
    singleton INTEGER PRIMARY KEY CHECK(singleton = 1),
    conversation_id TEXT NOT NULL REFERENCES chat_conversations(conversation_id)
);
CREATE TABLE chat_model_preference (
    singleton INTEGER PRIMARY KEY CHECK(singleton = 1),
    runtime TEXT NOT NULL CHECK(runtime IN ('mlx', 'ollama')),
    model TEXT CHECK(length(model) BETWEEN 1 AND 512)
);
CREATE TABLE chat_turns (
    turn_id TEXT PRIMARY KEY NOT NULL,
    conversation_id TEXT NOT NULL REFERENCES chat_conversations(conversation_id),
    position INTEGER NOT NULL CHECK(position >= 1),
    status TEXT NOT NULL CHECK(status IN ('active', 'completed', 'stopped', 'failed', 'interrupted')),
    prompt TEXT NOT NULL CHECK(length(CAST(prompt AS BLOB)) BETWEEN 1 AND 16384),
    answer TEXT CHECK(length(CAST(answer AS BLOB)) BETWEEN 1 AND 16384),
    runtime TEXT NOT NULL CHECK(runtime IN ('mlx', 'ollama')),
    model TEXT NOT NULL CHECK(length(model) BETWEEN 1 AND 512),
    context TEXT NOT NULL CHECK(json_valid(context) AND length(context) <= 512),
    cited_run_ids TEXT NOT NULL
        CHECK(json_valid(cited_run_ids) AND length(cited_run_ids) <= 512),
    created_at TEXT NOT NULL,
    finished_at TEXT,
    UNIQUE(conversation_id, position),
    CHECK((status = 'active') = (finished_at IS NULL)),
    CHECK((status = 'completed') = (answer IS NOT NULL))
);
CREATE UNIQUE INDEX chat_active_generation ON chat_turns(status) WHERE status = 'active';
CREATE INDEX chat_completed_history ON chat_turns(conversation_id, position DESC)
    WHERE status = 'completed';
CREATE INDEX study_operation_chat_origin ON study_operations(
    json_extract(record, '$.origin.conversation_id'),
    json_extract(record, '$.origin.turn_id'),
    created_at DESC,
    operation_id DESC
);

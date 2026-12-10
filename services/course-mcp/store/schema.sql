-- 课程 MCP 服务的表结构（SQLite 与 PostgreSQL 通用部分）
-- 时间统一存 ISO 8601 文本，便于跨库移植。

CREATE TABLE IF NOT EXISTS accounts (
    username        TEXT PRIMARY KEY,
    role            TEXT NOT NULL CHECK (role IN ('student', 'teacher')),
    student_id      TEXT,
    name            TEXT,
    class_name      TEXT,
    password_hash   TEXT NOT NULL,
    salt            TEXT NOT NULL,
    must_change     INTEGER NOT NULL DEFAULT 1,
    source          TEXT NOT NULL DEFAULT 'roster',
    created_at      TEXT NOT NULL,
    last_login_at   TEXT
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_accounts_student_id
    ON accounts (student_id) WHERE student_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS tokens (
    token_hash   TEXT PRIMARY KEY,
    username     TEXT NOT NULL,
    role         TEXT NOT NULL,
    issued_at    TEXT NOT NULL,
    expires_at   TEXT NOT NULL,
    revoked      INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS reports (
    report_id       TEXT PRIMARY KEY,
    student_id      TEXT NOT NULL,
    course_id       TEXT NOT NULL,
    course_version  TEXT NOT NULL,
    session_id      TEXT NOT NULL,
    tier            TEXT NOT NULL,
    period_from     TEXT NOT NULL,
    period_to       TEXT NOT NULL,
    schema_version  TEXT NOT NULL,
    received_at     TEXT NOT NULL,
    payload         TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_reports_student ON reports (student_id);

CREATE TABLE IF NOT EXISTS kp_stats (
    report_id           TEXT NOT NULL REFERENCES reports (report_id) ON DELETE CASCADE,
    kp_id               TEXT NOT NULL,
    state               TEXT NOT NULL,
    mastery_band        TEXT,
    attempts            INTEGER DEFAULT 0,
    correct_alone       INTEGER DEFAULT 0,
    correct_with_hint   INTEGER DEFAULT 0,
    wrong               INTEGER DEFAULT 0,
    hint_level_max      INTEGER,
    transfer_attempts   INTEGER DEFAULT 0,
    transfer_correct    INTEGER DEFAULT 0,
    questions           INTEGER DEFAULT 0,
    questions_open      INTEGER DEFAULT 0,
    reviews_due         INTEGER DEFAULT 0,
    reviews_done        INTEGER DEFAULT 0,
    duration_s          INTEGER,
    PRIMARY KEY (report_id, kp_id)
);

CREATE TABLE IF NOT EXISTS misconceptions (
    report_id  TEXT NOT NULL,
    kp_id      TEXT NOT NULL,
    code       TEXT NOT NULL,
    count      INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS content_gaps (
    report_id  TEXT NOT NULL,
    page_id    TEXT NOT NULL,
    kp_id      TEXT NOT NULL,
    count      INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS issues (
    issue_id    TEXT PRIMARY KEY,
    student_id  TEXT NOT NULL,
    course_id   TEXT NOT NULL,
    kp_id       TEXT NOT NULL,
    question    TEXT NOT NULL,
    context     TEXT,
    status      TEXT NOT NULL DEFAULT 'pending',
    created_at  TEXT NOT NULL,
    resolved_at TEXT
);

CREATE TABLE IF NOT EXISTS announcements (
    id           TEXT PRIMARY KEY,
    course_id    TEXT NOT NULL,
    title        TEXT NOT NULL,
    body         TEXT NOT NULL,
    tag          TEXT,
    published_at TEXT NOT NULL
);

-- 审计日志：谁在什么时候对谁做了什么。
-- 只记动作、对象与计数，不记上报内容或求助原文；学生删除数据时不清这张表（留痕本身就是目的）。
CREATE TABLE IF NOT EXISTS audit_log (
    audit_id    TEXT PRIMARY KEY,
    at          TEXT NOT NULL,
    actor       TEXT NOT NULL,
    actor_role  TEXT NOT NULL,
    action      TEXT NOT NULL,
    target      TEXT,
    detail      TEXT NOT NULL DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS idx_audit_at ON audit_log (at);
CREATE INDEX IF NOT EXISTS idx_audit_target ON audit_log (target);

-- 课程版本：教师发布新版课件时登记一条。最新一条即 get_course_version 的返回。
-- 上报只接受「已发布、且其后没有要求迁移的版本」；ord 是纳秒时间，同一秒连发也能排对先后。
CREATE TABLE IF NOT EXISTS course_versions (
    course_id           TEXT NOT NULL,
    tag                 TEXT NOT NULL,
    changelog           TEXT NOT NULL,
    migration_required  INTEGER NOT NULL DEFAULT 0,
    published_at        TEXT NOT NULL,
    published_by        TEXT NOT NULL,
    ord                 BIGINT NOT NULL,
    PRIMARY KEY (course_id, tag)
);

-- 求助的教师回复。单独一张表，已有库不用改 issues 表结构。
CREATE TABLE IF NOT EXISTS issue_replies (
    issue_id    TEXT PRIMARY KEY,
    reply       TEXT NOT NULL,
    replied_by  TEXT NOT NULL,
    replied_at  TEXT NOT NULL
);


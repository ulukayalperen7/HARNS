# Local Chat Streaming Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement task-by-task.

**Goal:** Stream real local-model responses with Stop and accurate terminal states.
**Architecture:** SSE from MLX/Ollama to the application; bounded per-generation events over the native bridge to React.
**Tech Stack:** Python http.client/threading, React/TypeScript, existing pywebview bridge.
**Spec:** ../specs/2026-11-20-local-chat-streaming-design.md

## Global Constraints

Fixed loopback endpoints, existing financial authority and tool budget, no GPU dependency in core, one active stream, no unverified partial response in subsequent model history.

## Review Focus

- Fragmented Unicode/SSE lines and fragmented tool calls must assemble correctly.
- Premature EOF, malformed/oversized events and missing finish must fail.
- Stop and late completion must not append a successful answer.
- Stale generation IDs cannot drain or cancel another generation.
- Runtime switching/navigation must preserve the right generation and history.

### Task 1: Runtime SSE

Files: local_chat.py, tests/test_local_chat.py or dedicated streaming test file.
- [x] Write and observe failing real HTTP tests for incremental text, fragmented tools, cancellation, malformed/truncated streams and unchanged allowlist limits.
- [x] Add optional emit callback and ChatCancellation to LocalChat.chat, preserving synchronous callers.
- [x] Run streaming and synchronous chat tests and static checks.

### Task 2: Native session lifecycle

Files: application/chat_sessions.py, interfaces/desktop_api.py, tests/test_chat_sessions.py, tests/test_desktop_api.py.
- [x] Observe failing tests for start/drain/stop, one-active-generation, stale identity and terminal failure.
- [x] Implement start_chat_stream({stream_id,request}), read_chat_stream({stream_id}), cancel_chat_stream({stream_id}); stream IDs are nonzero UUIDs. Read drains events and returns active state. Bound queued output and preserve cancellation through shutdown.
- [x] Run lifecycle/bridge tests.

### Task 3: Chat client and delivery

Files in HARNS-UI: src/components/chat-panel.tsx, src/lib/desktop.ts, minimal CSS if needed.
- [x] Render reset/delta/tool/done/error/cancelled events, retain only completed conversation history, add Stop, cancel on unmount, prevent stale polls.
- [x] Run UI build/lint and real local runtime streaming proof. Run full core and desktop tests, review, rebuild app/DMG and verify frozen MCP.
- [x] Update local-chat/status docs, commit on feature branches, publish core PR and merge only its green exact head under existing user authorization.

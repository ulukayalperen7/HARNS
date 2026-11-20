# Local chat streaming

The user requests SSE and a complete status summary. Chat receives incremental local-model text without changing financial authority.

## Approach

Use the local runtimes' OpenAI-compatible SSE response format. Deliver bounded events through the existing native bridge using short polling, keeping the HTTP asset server static-only. An additional browser-facing SSE API would duplicate authentication and request controls without improving this native client's model stream. The existing synchronous chat method remains available.

One active generation emits reset, delta and validated read-only tool activity. Only a complete done result enters conversation history. Stop cancels the upstream request; partial output stays visibly interrupted and is excluded from subsequent history. Failure, malformed streams and abrupt EOF never become successful replies. Requests keep the existing role, endpoint, model, output, tool and response-size bounds. Stream sessions remain in process memory and do not publish research or enter external MCP.

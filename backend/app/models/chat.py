"""Chat-related collection names and document shapes (informational).

chat_sessions:
{
  _id:         ObjectId,
  user_id:     ObjectId,  # owner
  title:       str,
  topic_label: str,       # set on first message: Coding|Math|Science|Writing|General
  created_at:  datetime,
  updated_at:  datetime,
}

messages:
{
  _id:              ObjectId,
  session_id:       ObjectId,
  user_id:          ObjectId,  # denormalized for auth checks + indexing
  role:             "user" | "assistant",
  content:          str,
  ts:               datetime,
  response_time_ms: int,       # assistant messages only
}
"""

SESSIONS_COLLECTION = "chat_sessions"
MESSAGES_COLLECTION = "messages"

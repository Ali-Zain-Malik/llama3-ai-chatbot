"""Chat-related collection names and document shapes (informational).

chat_sessions:
{
  _id:        ObjectId,
  user_id:    ObjectId,  # owner
  title:      str,
  created_at: datetime,
  updated_at: datetime,
}

messages:
{
  _id:        ObjectId,
  session_id: ObjectId,
  user_id:    ObjectId,  # denormalized for auth checks + indexing
  role:       "user" | "assistant",
  content:    str,
  ts:         datetime,
}
"""

SESSIONS_COLLECTION = "chat_sessions"
MESSAGES_COLLECTION = "messages"

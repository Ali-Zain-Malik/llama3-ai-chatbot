"""Chat-related collection names and document shapes (informational).

chat_sessions:
{
  _id:          ObjectId,
  user_id:      ObjectId,  # owner
  title:        str,
  topic_label:  str,       # active/latest topic classified via vector embedding
  topics:       list[str], # all distinct topics discussed in this session
  topic_groups: list[dict],# [{"topic": str, "message_ids": [ObjectId], "count": int, "updated_at": datetime}]
  created_at:   datetime,
  updated_at:   datetime,
}

messages:
{
  _id:              ObjectId,
  session_id:       ObjectId,
  user_id:          ObjectId,  # denormalized for auth checks + indexing
  role:             "user" | "assistant",
  content:          str,
  topic:            str,       # semantic topic classified via vector embedding
  ts:               datetime,
  response_time_ms: int,       # assistant messages only
}
"""

SESSIONS_COLLECTION = "chat_sessions"
MESSAGES_COLLECTION = "messages"
TOPIC_GROUPS_COLLECTION = "topic_groups"

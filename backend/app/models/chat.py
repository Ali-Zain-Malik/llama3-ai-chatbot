"""Chat-related collection names and document shapes (informational).

chat_sessions:
{
  _id:          ObjectId,
  user_id:      ObjectId,  # owner
  title:        str,
  topic_label:  str,       # active/latest topic name
  topics:       list[dict],# [{id, name, turn_count, last_active_at}]
  created_at:   datetime,
  updated_at:   datetime,
}

session_topics:
{
  _id:         ObjectId,
  session_id:  ObjectId,
  user_id:     ObjectId,          # tenant scoping
  name:        str,               # display "Category > Subcategory"
  name_key:    str,               # normalized lowercase key; unique with session_id
  centroid:    list[float],       # running mean vector (768-dim float array)
  embed_count: int,               # number of prompt vectors incorporated in centroid
  created_at:  datetime,
}

messages:
{
  _id:              ObjectId,
  session_id:       ObjectId,
  user_id:          ObjectId,  # denormalized for auth checks + indexing
  turn_id:          ObjectId,  # shared by both user prompt & assistant reply
  topic_id:         ObjectId,  # FK to session_topics._id
  role:             "user" | "assistant",
  content:          str,
  topic:            str,       # denormalized topic name string for analytics
  ts:               datetime,
  response_time_ms: int,       # assistant messages only
}
"""

SESSIONS_COLLECTION = "chat_sessions"
MESSAGES_COLLECTION = "messages"
TOPICS_COLLECTION = "session_topics"

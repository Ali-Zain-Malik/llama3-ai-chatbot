"""Feedback collection — one row per assistant message that received feedback.

feedback:
{
  _id:          ObjectId,
  message_id:   ObjectId,  # FK to messages._id; unique
  session_id:   ObjectId,  # FK to chat_sessions._id; denormalized for listing
  user_id:      ObjectId,  # FK to users._id; denormalized for auth/scoping
  rating:       int,       # 1..5
  correctness:  "correct" | "partially" | "incorrect",
  length_type:  "too_short" | "just_right" | "too_long",
  created_at:   datetime,
  updated_at:   datetime,
}
"""

FEEDBACK_COLLECTION = "feedback"

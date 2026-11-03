"""Feedback collection — one row per assistant message that received feedback.

feedback:
{
  _id:          ObjectId,
  message_id:   ObjectId,  # FK to messages._id; unique
  session_id:   ObjectId,  # FK to chat_sessions._id; denormalized for listing
  user_id:      ObjectId,  # FK to users._id; denormalized for auth/scoping
  rating:       int,       # 1..4 (4-star rating system)
  correctness:  "correct" | "partially" | "incorrect",
  length_type:  "short" | "to_the_point" | "lengthy",
  created_at:   datetime,
  updated_at:   datetime,
}
"""

FEEDBACK_COLLECTION = "feedback"

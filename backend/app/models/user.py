"""User document shape stored in MongoDB.

Stored as a regular dict in the `users` collection; this module
documents the expected keys.

{
  "_id":             ObjectId,
  "email":           str (unique, lowercased),
  "name":            str,
  "google_id":       str,                # Google subject identifier
  "auth_provider":   "google",
  "created_at":      datetime,
  "updated_at":      datetime,
}
"""

USERS_COLLECTION = "users"

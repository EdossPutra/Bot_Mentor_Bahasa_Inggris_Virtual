from src.repository.chat_repository import ChatRepository

repo = ChatRepository()
result = (
    repo.supabase.table("chat_user")
    .insert({"user_id": 999, "user_name": "tes", "chat_id": 999})
    .execute()
)
print("DATA:", result.data)
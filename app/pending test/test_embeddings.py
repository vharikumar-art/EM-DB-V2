from app.chatbot.embeddings import get_embeddings_model

embeddings = get_embeddings_model()

result = embeddings.embed_query("How do I create an email campaign?")

print("Vector dimensions:", len(result))
print("First 5 values of the vector:", result[:5])
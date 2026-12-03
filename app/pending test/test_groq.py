from app.chatbot.chain import get_chat_model


# Connect to Groq
llm = get_chat_model()

# send a test message
response = llm.invoke("Hello, bro! How are you doing today?, please respond in a friendly and casual manner.")

# Print the AI response
print("AI Response:", response.content)

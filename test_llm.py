
from utils.config import get_llm

llm = get_llm()

response = llm.invoke(
    "You are DataPilot AI, an intelligent business "
    "analytics assistant. Introduce yourself in two sentences."
)

print("\n=== DataPilot AI ===\n")
print(response.content)

import os
import json
import httpx

OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"


class OpenRouterClient:
    def __init__(self, api_key: str | None = None, model: str = "openai/gpt-4o-mini"):
        self.api_key = api_key or os.environ.get("OPENROUTER_API_KEY")
        if not self.api_key:
            raise ValueError("OPENROUTER_API_KEY is required")
        self.model = model

    async def chat(self, messages: list[dict], temperature: float = 0.7) -> str:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                OPENROUTER_API_URL,
                headers=headers,
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
            return data["choices"][0]["message"]["content"]

    async def generate_riddle(self, difficulty: str = "medium", category: str = "classic") -> dict:
        difficulty_guidance = {
            "easy": "Simple, straightforward riddle suitable for beginners. Clear clues, obvious wordplay.",
            "medium": "Moderate challenge with some wordplay or lateral thinking required.",
            "hard": "Complex riddle requiring creative thinking, multiple layers of meaning, or obscure references.",
        }

        category_guidance = {
            "wordplay": "Focus on puns, homophones, or word meanings",
            "logic": "Requires logical deduction or reasoning",
            "lateral_thinking": "Needs thinking outside the box, unexpected solutions",
            "math": "Involves numbers, counting, or mathematical concepts",
            "nature": "About animals, plants, weather, or natural phenomena",
            "objects": "About everyday objects or things around us",
            "classic": "Traditional riddle format, timeless style",
        }

        prompt = f"""Generate a creative riddle.

Difficulty: {difficulty}
- {difficulty_guidance.get(difficulty, difficulty_guidance['medium'])}

Category: {category}
- {category_guidance.get(category, category_guidance['classic'])}

Return ONLY a valid JSON object with this exact format (no markdown, no extra text):
{{"riddle": "the riddle question", "answer": "the correct answer", "hints": ["hint1", "hint2"], "explanation": "brief explanation of why this is the answer"}}

Requirements:
- The riddle should be original and clever
- The answer should be a single word or short phrase
- Hints should be helpful but not give away the answer
- The explanation helps understand the wordplay or logic"""

        response = await self.chat([{"role": "user", "content": prompt}], temperature=0.9)
        try:
            return json.loads(response.strip())
        except json.JSONDecodeError:
            import re
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            raise ValueError(f"Failed to parse riddle response: {response}")

    async def evaluate_answer(self, riddle: str, correct_answer: str, user_answer: str) -> dict:
        prompt = f"""Evaluate if the user's answer to this riddle is correct.

Riddle: {riddle}
Correct Answer: {correct_answer}
User's Answer: {user_answer}

Return ONLY a valid JSON object with this exact format (no markdown, no extra text):
{{"is_correct": true/false, "score": 0-100, "feedback": "brief explanation", "similarity": "exact/close/partial/wrong"}}

Scoring Guide:
- 100: Exact match or perfect semantic equivalent
- 80-99: Very close, minor wording difference
- 50-79: Partially correct, got the concept
- 1-49: Related but not the answer
- 0: Completely wrong

Be lenient - accept answers that are semantically equivalent."""

        response = await self.chat([{"role": "user", "content": prompt}], temperature=0.3)
        try:
            return json.loads(response.strip())
        except json.JSONDecodeError:
            import re
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            # Default response if parsing fails
            is_correct = correct_answer.lower().strip() in user_answer.lower()
            return {
                "is_correct": is_correct,
                "score": 100 if is_correct else 0,
                "feedback": "Automatic evaluation",
                "similarity": "exact" if is_correct else "wrong"
            }
